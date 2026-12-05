"""Testy modułu C2: drogi ewakuacji i ruch ludzi."""

import pytest

from fireevac.contracts.models import (
    Building,
    DetectorState,
    DoorState,
    Mobility,
    Person,
    PersonStatus,
    RoomState,
    SimulationSnapshot,
    read_json,
)
from fireevac.main import DEFAULT_CONFIG, load_config
from fireevac.simulation.crowd import move_people
from fireevac.simulation.routing import compute_routes, distance, room_center

CONFIG = load_config(DEFAULT_CONFIG)


@pytest.fixture
def building() -> Building:
    return read_json(CONFIG.example_building, Building)


@pytest.fixture
def snapshot() -> SimulationSnapshot:
    return read_json(CONFIG.example_snapshot, SimulationSnapshot)


def routes_by_room(building, rooms, doors):
    return {r.from_room_id: r for r in compute_routes(building, rooms, doors)}


def test_route_from_every_non_exit_room(building, snapshot):
    routes = routes_by_room(building, snapshot.rooms, snapshot.doors)
    assert set(routes) == {r.id for r in building.rooms if not r.is_exit}
    snapshot.model_copy(update={"routes": list(routes.values())}).validate_against(building)


def test_safe_routes_near_k2(building, snapshot):
    routes = routes_by_room(building, snapshot.rooms, snapshot.doors)
    for room_id in ("KOR-1", "412A", "412B", "KUCHNIA"):
        assert routes[room_id].safe
        assert routes[room_id].exit_room_id == "K2"


def test_no_safe_route_behind_smoke(building, snapshot):
    routes = routes_by_room(building, snapshot.rooms, snapshot.doors)
    route = routes["416B"]
    assert not route.safe
    assert "KOR-2" in route.path  # jedyna droga prowadzi przez zadymiony korytarz


def test_unblocked_k3_gives_safe_route(building, snapshot):
    doors = [d.model_copy(update={"is_blocked": False}) for d in snapshot.doors]
    route = routes_by_room(building, snapshot.rooms, doors)["416B"]
    assert route.safe
    assert route.path == ["416B", "KOR-3", "K3"]


# ------------------------------------------------------------ początek ewakuacji (C2.2)


def unaware_people(building):
    rooms = [r for r in building.rooms if not r.is_exit]
    return [
        Person(id=f"P{i}", room_id=r.id, status=PersonStatus.UNAWARE) for i, r in enumerate(rooms)
    ]


def statuses(building, time_s, drills_done=False, smoky_room=None, alarm_at=None):
    rooms = [
        RoomState(room_id=r.id, smoke=0.5 if r.id == smoky_room else 0.0) for r in building.rooms
    ]
    detectors = [
        DetectorState(detector_id=d.id, triggered=alarm_at is not None, triggered_at_s=alarm_at)
        for d in building.detectors
    ]
    people = move_people(
        building,
        unaware_people(building),
        rooms,
        detectors,
        calm(building)[1],
        time_s,
        drills_done,
        CONFIG.simulation,
    )
    return {p.room_id: p.status for p in people}


def test_without_drills_people_hesitate(building):
    assert set(statuses(building, 60).values()) == {PersonStatus.UNAWARE}


def test_with_drills_people_react_fast(building):
    assert set(statuses(building, 45, drills_done=True).values()) == {PersonStatus.EVACUATING}


def test_smoke_in_room_means_immediate_reaction(building):
    result = statuses(building, 0, smoky_room="416B")
    assert result.pop("416B") == PersonStatus.EVACUATING
    assert set(result.values()) == {PersonStatus.UNAWARE}


def test_alarm_shortens_hesitation(building):
    assert set(statuses(building, 89, alarm_at=30).values()) == {PersonStatus.UNAWARE}
    assert set(statuses(building, 90, alarm_at=30).values()) == {PersonStatus.EVACUATING}


# ------------------------------------------------------------ ruch ludzi (C2.3)


def calm(building):
    """Budynek bez zagrożeń: wszystkie przejścia drożne, nic nie zablokowane."""
    rooms = [RoomState(room_id=r.id) for r in building.rooms]
    doors = [DoorState(door_id=d.id) for d in building.doors]
    return rooms, compute_routes(building, rooms, doors)


def run(building, people, ticks):
    rooms, routes = calm(building)
    for t in range(ticks):
        people = move_people(building, people, rooms, [], routes, t, False, CONFIG.simulation)
    return people


def ticks_to_evacuate(building, person, limit=120):
    for t in range(1, limit):
        if run(building, [person], t)[0].status == PersonStatus.EVACUATED:
            return t
    raise AssertionError("osoba nie dotarła do wyjścia")


def evacuating(person_id, room_id, mobility=Mobility.NORMAL):
    return Person(id=person_id, room_id=room_id, status=PersonStatus.EVACUATING, mobility=mobility)


def test_unaware_people_stand_still(building):
    person = Person(id="P1", room_id="412B", status=PersonStatus.UNAWARE)
    assert run(building, [person], 10) == [person]


def test_person_walks_to_exit(building):
    # droga: środek 412B -> drzwi do KOR-1 -> drzwi do K2
    points = [room_center(building.room("412B"))]
    points += [building.door(d).position for d in ("D-412B", "D-K2")]
    px = sum(distance(a, b) for a, b in zip(points, points[1:], strict=False))
    meters = px * building.floors[0].meters_per_pixel
    expected = meters / CONFIG.simulation["people"]["speed_normal_m_s"]
    assert abs(ticks_to_evacuate(building, evacuating("P1", "412B")) - expected) <= 1


def test_reduced_mobility_is_slower(building):
    normal = ticks_to_evacuate(building, evacuating("P1", "416B"))
    reduced = ticks_to_evacuate(building, evacuating("P1", "416B", Mobility.REDUCED))
    assert abs(reduced - 2 * normal) <= 2


def test_door_congestion(building):
    door = building.doors_between("412B", "KOR-1")[0]
    crowd = [
        evacuating(f"P{i}", "412B").model_copy(update={"position": door.position})
        for i in range(10)
    ]
    after = run(building, crowd, 1)
    assert sum(p.room_id == "412B" for p in after) == 9  # przez drzwi przeszła 1 osoba


# ------------------------------------------------------------ uwięzieni i nieprzytomni (C2.4)


def after_one_tick(building, snapshot, room_id, doors=None):
    doors = doors or snapshot.doors
    routes = compute_routes(building, snapshot.rooms, doors)
    person = evacuating("P1", room_id)
    args = (snapshot.rooms, snapshot.detectors, routes, snapshot.time_s, False)
    return move_people(building, [person], *args, CONFIG.simulation)[0]


def test_no_safe_route_means_trapped(building, snapshot):
    person = after_one_tick(building, snapshot, "416B")
    assert person.status == PersonStatus.TRAPPED
    assert person.room_id == "416B"


def test_trapped_person_escapes_when_exit_unblocked(building, snapshot):
    doors = [d.model_copy(update={"is_blocked": False}) for d in snapshot.doors]
    assert after_one_tick(building, snapshot, "416B", doors).status == PersonStatus.EVACUATING


def test_smoke_only_in_own_room_does_not_trap(building, snapshot):
    person = after_one_tick(building, snapshot, "KOR-2")  # zadymiony, ale KOR-1 jest wolny
    assert person.status == PersonStatus.EVACUATING


def test_fire_incapacitates(building, snapshot):
    person = after_one_tick(building, snapshot, "414A")
    assert person.status == PersonStatus.INCAPACITATED
    assert person.position is None  # nie ruszyła się ze środka pokoju (brak pozycji startowej)


def test_light_smoke_does_not_stop_escape(building, snapshot):
    assert after_one_tick(building, snapshot, "KOR-1").status == PersonStatus.EVACUATING
