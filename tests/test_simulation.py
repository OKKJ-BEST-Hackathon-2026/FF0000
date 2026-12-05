"""C1 — zagrożenie i silnik. Testy C2 można dopisać w oddzielnej sekcji."""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from fireevac.contracts.models import (
    Building,
    DetectorKind,
    DetectorState,
    Mobility,
    PeopleGroup,
    PersonStatus,
    RoomState,
    Route,
    Scenario,
    SimulationStatus,
    read_json,
)
from fireevac.contracts.ports import SimulationEngine
from fireevac.simulation import crowd, routing
from fireevac.simulation.detectors import update_detectors
from fireevac.simulation.engine import Engine, SimulationSettings
from fireevac.simulation.hazards import advance_hazards, initial_hazards

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def demo():
    config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    building = read_json(ROOT / config["example_building"], Building)
    return building, Scenario.model_validate(config["scenario"]), config["simulation"]


@pytest.fixture
def c1_demo(demo, monkeypatch):
    # Testy jednostkowe C1 izolują moduł C2; testy integracyjne używają jego kodu.
    monkeypatch.setattr(routing, "compute_routes", lambda building, rooms, doors: [])
    monkeypatch.setattr(crowd, "move_people", lambda **kwargs: kwargs["people"])
    return demo


def test_c1_reset_and_clock(c1_demo):
    building, scenario, settings = c1_demo
    engine = Engine()
    assert isinstance(engine, SimulationEngine)
    with pytest.raises(RuntimeError, match="reset"):
        engine.step()
    scenario = scenario.model_copy(update={"duration_s": 10.5})
    initial = engine.reset(building, scenario, {**settings, "tick_s": 3})
    assert (initial.tick, initial.time_s, initial.status) == (0, 0, SimulationStatus.RUNNING)
    assert len(initial.people) == sum(r.capacity for r in building.rooms)
    assert len({p.id for p in initial.people}) == len(initial.people)
    assert all(p.status == PersonStatus.UNAWARE for p in initial.people)
    assert all(p.position is not None for p in initial.people)
    assert {r.room_id for r in initial.rooms} == {r.id for r in building.rooms}
    assert {d.door_id for d in initial.doors} == {d.id for d in building.doors}
    assert {d.detector_id for d in initial.detectors} == {d.id for d in building.detectors}
    assert {r.room_id for r in initial.rooms if r.fire > 0} == set(scenario.fire_origin_room_ids)
    assert {d.door_id for d in initial.doors if d.is_blocked} == set(scenario.blocked_door_ids)
    assert initial.routes == []
    for t in (3, 6, 9, 10.5):
        current = engine.step()
        assert current.time_s == t
        assert current.people == initial.people
        assert current.routes == []
        current.validate_against(building)
    assert current.tick == 4
    assert current.status == SimulationStatus.FINISHED
    assert engine.step() == current
    assert engine.reset(building, scenario, {**settings, "tick_s": 3}) == initial


def test_c1_explicit_people_and_snapshot_independence(c1_demo):
    building, scenario, settings = c1_demo
    scenario = scenario.model_copy(update={"people": [
        PeopleGroup(room_id="416B", count=1, mobility=Mobility.REDUCED),
        PeopleGroup(room_id="414A", count=2),
    ]})
    engine = Engine()
    first = engine.reset(building, scenario, settings)
    assert [(p.room_id, p.mobility) for p in first.people] == [
        ("416B", Mobility.REDUCED), ("414A", Mobility.NORMAL), ("414A", Mobility.NORMAL),
    ]
    assert all(p.source.value == "simulation" and p.confidence == 1 for p in first.people)
    first.people.clear()
    first.rooms.clear()
    second = engine.step()
    assert len(second.people) == 3
    assert len(second.rooms) == len(building.rooms)


@pytest.mark.parametrize("settings", [
    {"tick_s": 0}, {"tick_s": float("inf")}, {"fire": {"growth_per_s": -1}},
    {"smoke": {"detector_threshold": 1.1}}, {"smoke": {"typo": 1}},
    {"fire": {"heat_detector_threshold_c": 10}},
])
def test_c1_invalid_settings(c1_demo, settings):
    building, scenario, _ = c1_demo
    with pytest.raises(ValidationError):
        Engine().reset(building, scenario, settings)


def test_c1_invalid_scenario(c1_demo):
    building, scenario, settings = c1_demo
    with pytest.raises(ValueError, match="nieistniejącym"):
        Engine().reset(building, scenario.model_copy(update={
            "fire_origin_room_ids": ["UNKNOWN"],
        }), settings)


def test_c1_demo_hazards_and_alarm_order(c1_demo):
    building, scenario, settings = c1_demo
    engine = Engine()
    initial = engine.reset(building, scenario, settings)
    for _ in range(120):
        snapshot = engine.step()
    rooms = {r.room_id: r for r in snapshot.rooms}
    assert {r.room_id for r in snapshot.rooms if r.fire > 0} == {"414A"}
    assert rooms["414A"].fire == pytest.approx(0.8, abs=0.1)
    assert rooms["414A"].smoke > 0.85
    assert not rooms["414A"].passable
    assert not rooms["KOR-2"].passable
    assert rooms["KOR-1"].passable and rooms["KOR-3"].passable
    assert rooms["KOR-2"].smoke > rooms["KOR-1"].smoke > rooms["K2"].smoke
    assert rooms["KOR-2"].smoke > rooms["KOR-3"].smoke > rooms["K3"].smoke
    detectors = {d.detector_id: d for d in snapshot.detectors}
    assert 0 < detectors["CZ-414A"].triggered_at_s < detectors["CZ-KOR-2"].triggered_at_s
    for detector in ("CZ-KOR-1", "CZ-KOR-3"):
        assert detectors["CZ-KOR-2"].triggered_at_s < detectors[detector].triggered_at_s <= 120
    assert not detectors["ROP-K2"].triggered
    assert not detectors["CZ-KUCHNIA"].triggered
    assert snapshot.doors == initial.doors
    for _ in range(180):
        snapshot = engine.step()
    rooms = {r.room_id: r for r in snapshot.rooms}
    assert rooms["KOR-2"].fire > 0
    assert not rooms["KOR-1"].passable and not rooms["KOR-3"].passable
    assert rooms["414B"].fire == 0  # zamknięte drzwi
    assert all(0 <= r.fire <= 1 and 0 <= r.smoke <= 1 for r in snapshot.rooms)
    assert {d.detector_id: d for d in snapshot.detectors}["CZ-414A"] == detectors["CZ-414A"]
    snapshot.validate_against(building)


def test_c1_fire_spreads_only_one_edge_and_respects_closed_doors(c1_demo):
    building, scenario, settings = c1_demo
    config = SimulationSettings.model_validate(settings)
    rooms, doors = initial_hazards(building, scenario, config.fire, config.smoke)
    rooms = [r.model_copy(update={"fire": 1.0, "smoke": 1.0})
             if r.room_id == "414A" else r for r in rooms]
    result = advance_hazards(building, rooms, doors, 1, config.fire, config.smoke)
    assert {r.room_id for r in result if r.fire > 0} == {"414A", "KOR-2"}
    assert {r.room_id for r in result if r.smoke > 0} == {"414A", "KOR-2"}
    doors = [d.model_copy(update={"is_open": False}) if d.door_id == "D-414A" else d
             for d in doors]
    result = advance_hazards(building, rooms, doors, 1, config.fire, config.smoke)
    assert {r.room_id for r in result if r.fire > 0} == {"414A"}
    assert 0 < next(r.smoke for r in result if r.room_id == "KOR-2") < 0.024


def test_c1_fuel_load_and_multiple_origins(c1_demo):
    building, scenario, settings = c1_demo
    scenario = scenario.model_copy(update={"fire_origin_room_ids": ["414A", "KOR-1"]})
    engine = Engine()
    engine.reset(building, scenario, settings)
    for _ in range(30):
        snapshot = engine.step()
    rooms = {r.room_id: r for r in snapshot.rooms}
    assert rooms["414A"].fire > rooms["KOR-1"].fire > 0


def test_c1_detector_thresholds_and_latching(c1_demo):
    building, _, settings = c1_demo
    config = SimulationSettings.model_validate(settings)
    states = [RoomState(room_id=r.id, temperature_c=20) for r in building.rooms]
    alarm_rooms = {d.room_id for d in building.detectors if d.kind == DetectorKind.HEAT}
    hot = [r.model_copy(update={"temperature_c": config.fire.heat_detector_threshold_c})
           if r.room_id in alarm_rooms else r for r in states]
    previous = update_detectors(building, hot, [], 10, config.fire, config.smoke)
    for detector, state in zip(building.detectors, previous, strict=True):
        assert state.triggered == (detector.kind == DetectorKind.HEAT)
        assert state.triggered_at_s == (10 if state.triggered else None)
    # ROP może mieć alarm po zgłoszeniu zewnętrznym, nigdy sam od dymu.
    previous = [DetectorState(detector_id=d.id, triggered=True, triggered_at_s=12)
                if d.kind == DetectorKind.MANUAL_CALL_POINT else state
                for d, state in zip(building.detectors, previous, strict=True)]
    after = update_detectors(building, states, previous, 20, config.fire, config.smoke)
    assert after == previous


def test_c1_coarse_tick_preserves_hazard_progress(c1_demo):
    building, scenario, settings = c1_demo
    fine, coarse = Engine(), Engine()
    fine.reset(building, scenario, {**settings, "tick_s": 1})
    coarse.reset(building, scenario, {**settings, "tick_s": 30})
    for _ in range(120):
        a = fine.step()
    for _ in range(4):
        b = coarse.step()
    assert a.time_s == b.time_s == 120
    assert a.rooms == b.rooms and a.detectors == b.detectors


def test_c1_c2_integration_order(c1_demo, monkeypatch):
    building, scenario, settings = c1_demo
    calls = []
    exit_id = next(r.id for r in building.rooms if r.is_exit)
    route = Route(from_room_id=exit_id, path=[exit_id], exit_room_id=exit_id,
                  length_m=0, safe=True)

    def compute_routes(building, rooms, doors):
        calls.append(("routes", {"building": building, "rooms": rooms, "doors": doors}))
        return [route]

    def move_people(**kwargs):
        calls.append(("people", kwargs))
        return kwargs["people"]

    monkeypatch.setattr(routing, "compute_routes", compute_routes, raising=False)
    monkeypatch.setattr(crowd, "move_people", move_people, raising=False)
    engine = Engine()
    engine.reset(building, scenario, {**settings, "people": {"example": True}})
    assert [name for name, _ in calls] == ["routes"]
    snapshot = engine.step()
    assert [name for name, _ in calls] == ["routes", "routes", "people"]
    assert calls[-2][1] == {"building": building, "rooms": snapshot.rooms, "doors": snapshot.doors}
    assert calls[-1][1]["rooms"] == snapshot.rooms
    assert calls[-1][1]["detectors"] == snapshot.detectors
    assert calls[-1][1]["routes"] == [route]
    assert calls[-1][1]["settings"]["people"] == {"example": True}
    assert calls[-1][1]["settings"]["tick_s"] == snapshot.time_s
    assert calls[-1][1]["drills_done"] == scenario.drills_done
    assert calls[-1][1]["time_s"] == snapshot.time_s
    assert snapshot.routes == [route]


@pytest.mark.parametrize("blocked", [True, False])
def test_c1_c2_real_routing_over_demo(demo, monkeypatch, blocked):
    """Prawdziwy C2.1: nowe zagrożenia zmieniają trasy w stopklatkach silnika."""
    building, scenario, settings = demo
    scenario = scenario.model_copy(update={"blocked_door_ids": ["D-K3"] if blocked else []})
    monkeypatch.setattr(crowd, "move_people", lambda **kwargs: kwargs["people"])
    engine = Engine()
    initial = engine.reset(building, scenario, settings)
    snapshot = initial
    assert {r.from_room_id for r in initial.routes} == {
        r.id for r in building.rooms if not r.is_exit
    }
    assert all(r.safe for r in initial.routes)
    for _ in range(120):
        snapshot = engine.step()
        snapshot.validate_against(building)
        passable = {r.room_id for r in snapshot.rooms if r.passable}
        blocked_doors = {d.door_id for d in snapshot.doors if d.is_blocked}
        for route in snapshot.routes:
            if route.safe:
                assert set(route.path) <= passable
            for a, b in zip(route.path, route.path[1:], strict=False):
                assert any(d.id not in blocked_doors for d in building.doors_between(a, b))
    assert snapshot.time_s == 120
    assert snapshot.routes == routing.compute_routes(building, snapshot.rooms, snapshot.doors)
    routes = {r.from_room_id: r for r in snapshot.routes}
    for room_id in ("KOR-1", "412A", "412B", "KUCHNIA"):
        assert routes[room_id].safe and routes[room_id].exit_room_id == "K2"
    assert routes["416B"].safe is not blocked
    if blocked:
        assert "KOR-2" in routes["416B"].path
    else:
        assert routes["416B"].path == ["416B", "KOR-3", "K3"]
    assert snapshot.people == initial.people
    assert len(snapshot.people) == 20
    assert snapshot.routes != initial.routes


def test_c1_c2_full_demo(demo):
    """Całe C2.4: ruch, zablokowanie drogi, zachowanie liczby osób i koniec."""
    building, scenario, settings = demo
    engine = Engine()
    initial = engine.reset(building, scenario, settings)
    ids = {p.id for p in initial.people}
    snapshot = initial
    moved = False
    for _ in range(120):
        snapshot = engine.step()
        moved |= any(p.position is not None and p.position != old.position
                     for p, old in zip(snapshot.people, initial.people, strict=True))
        assert {p.id for p in snapshot.people} == ids
        snapshot.validate_against(building)
    assert moved
    assert any(p.status == PersonStatus.EVACUATED for p in snapshot.people)
    assert any(p.status == PersonStatus.TRAPPED for p in snapshot.people)
    assert not next(r.passable for r in snapshot.rooms if r.room_id == "KOR-2")
    assert all(p.room_id is None and p.position is None
               for p in snapshot.people if p.status == PersonStatus.EVACUATED)
    evacuated = {p.id for p in snapshot.people if p.status == PersonStatus.EVACUATED}
    while snapshot.status != SimulationStatus.FINISHED:
        snapshot = engine.step()
        assert {p.id for p in snapshot.people} == ids
        assert evacuated <= {p.id for p in snapshot.people if p.status == PersonStatus.EVACUATED}
        snapshot.validate_against(building)
    assert snapshot.time_s == scenario.duration_s
    assert engine.step() == snapshot


def test_c1_c2_drills_and_open_exit(demo):
    building, scenario, settings = demo

    def evacuated_after(seconds, **updates):
        engine = Engine()
        snapshot = engine.reset(building, scenario.model_copy(update=updates), settings)
        for _ in range(seconds):
            snapshot = engine.step()
        return sum(p.status == PersonStatus.EVACUATED for p in snapshot.people)

    assert evacuated_after(60, drills_done=True) > evacuated_after(60, drills_done=False)
    assert evacuated_after(120, blocked_door_ids=[]) > evacuated_after(120)


def test_c1_c2_incapacitation_persists(demo):
    building, scenario, settings = demo
    scenario = scenario.model_copy(update={"people": [PeopleGroup(room_id="414A", count=1)]})
    settings = {**settings, "fire": {**settings["fire"], "initial_intensity": 0.6}}
    engine = Engine()
    initial = engine.reset(building, scenario, settings)
    first = engine.step()
    assert first.people[0].status == PersonStatus.INCAPACITATED
    assert first.people[0].position == initial.people[0].position
    assert engine.step().people == first.people


def test_c1_c2_fractional_final_tick(demo, monkeypatch):
    building, scenario, settings = demo
    scenario = scenario.model_copy(update={"duration_s": 2.5, "drills_done": True})
    actual = crowd.move_people
    steps = []

    def spy(**kwargs):
        steps.append((kwargs["time_s"], kwargs["settings"]["tick_s"], kwargs["drills_done"]))
        return actual(**kwargs)

    monkeypatch.setattr(crowd, "move_people", spy)
    engine = Engine()
    engine.reset(building, scenario, {**settings, "tick_s": 2})
    engine.step()
    final = engine.step()
    assert steps == [(2, 2, True), (2.5, 0.5, True)]
    assert final.status == SimulationStatus.FINISHED
    assert engine.step() == final
