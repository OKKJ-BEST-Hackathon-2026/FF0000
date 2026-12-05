"""Testy agenta: meldunek z faktów i szablon (wersja podstawowa - tylko pożar, bez ludzi)."""

import pytest

from fireevac.agent.advisor import ReportAdvisor, grouped, render_report, room_label
from fireevac.agent.situation import build_situation_report
from fireevac.contracts.models import (
    Building,
    DetectorState,
    Priority,
    RoomState,
    SimulationSnapshot,
    read_json,
)
from fireevac.contracts.ports import Advisor
from fireevac.main import DEFAULT_CONFIG, load_config

CONFIG = load_config(DEFAULT_CONFIG)


@pytest.fixture
def building() -> Building:
    return read_json(CONFIG.example_building, Building)


@pytest.fixture
def snapshot() -> SimulationSnapshot:
    return read_json(CONFIG.example_snapshot, SimulationSnapshot)


def with_rooms(snapshot: SimulationSnapshot, **changes: dict) -> SimulationSnapshot:
    """Kopia snapshotu ze zmienionym stanem wybranych pomieszczeń."""
    rooms = [
        s.model_copy(update=changes[s.room_id]) if s.room_id in changes else s
        for s in snapshot.rooms
    ]
    return snapshot.model_copy(update={"rooms": rooms})


def test_report_for_example_snapshot(building: Building, snapshot: SimulationSnapshot) -> None:
    report = build_situation_report(building, snapshot)

    assert report.seconds_since_first_alarm == 85.0  # 120 s stopklatki - czujka w 414A po 35 s
    assert report.alarm_order_room_ids == ["414A", "KOR-2", "KOR-1", "KOR-3"]
    assert report.rooms_on_fire == ["414A"]
    assert report.fire_seats == 1
    assert report.impassable_rooms == ["414A", "KOR-2"]
    assert report.blocked_exits == ["K3"]
    assert report.open_exits == ["K2"]


def test_basic_report_leaves_out_people_and_hazards(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    report = build_situation_report(building, snapshot)

    assert report.people_in_building is None  # nie wiadomo, a nie 0
    assert report.people_trapped == []
    assert report.recommended_teams is None
    assert report.hazardous_materials == []  # nie mamy tej informacji


def test_manual_call_point_is_an_alarm_but_not_smoke(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    only_manual = snapshot.model_copy(
        update={
            "detectors": [DetectorState(detector_id="ROP-K2", triggered=True, triggered_at_s=100.0)]
        }
    )
    report = build_situation_report(building, only_manual)

    assert report.seconds_since_first_alarm == 20.0
    assert report.alarm_order_room_ids == []


def test_separate_fires_are_separate_seats(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    two_fires = with_rooms(snapshot, **{"412A": {"fire": 0.5}})
    assert build_situation_report(building, two_fires).fire_seats == 2

    spread = with_rooms(snapshot, **{"KOR-2": {"fire": 0.3}, "413A": {"fire": 0.2}})
    report = build_situation_report(building, spread)
    assert report.rooms_on_fire == ["414A", "413A", "KOR-2"]
    assert report.fire_seats == 1


def test_impassable_exit_is_blocked(building: Building, snapshot: SimulationSnapshot) -> None:
    report = build_situation_report(building, with_rooms(snapshot, K2={"passable": False}))

    assert report.blocked_exits == ["K2", "K3"]
    assert report.open_exits == []


def test_quiet_building(building: Building, snapshot: SimulationSnapshot) -> None:
    quiet = snapshot.model_copy(
        update={
            "rooms": [RoomState(room_id=r.id) for r in building.rooms],
            "doors": [],
            "detectors": [],
        }
    )
    report = build_situation_report(building, quiet)

    assert report.seconds_since_first_alarm is None
    assert report.alarm_order_room_ids == []
    assert report.rooms_on_fire == []
    assert report.fire_seats == 0
    assert report.impassable_rooms == []
    assert report.blocked_exits == []
    assert report.open_exits == ["K2", "K3"]


# ------------------------------------------------------------ meldunek z szablonu


def text_for(building: Building, snapshot: SimulationSnapshot) -> str:
    return render_report(building, build_situation_report(building, snapshot))


async def test_advisory_for_example_snapshot(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    advisor = ReportAdvisor()
    advisory = await advisor.assess(building, snapshot)

    assert isinstance(advisor, Advisor)
    assert advisory.based_on_tick == 120
    assert advisory.priority is Priority.CRITICAL
    assert advisory.title == "Pożar: pokój 414A"
    assert advisory.room_ids == ["414A", "KOR-2", "K3"]
    assert advisory.text == (
        "KRYTYCZNE. IV piętro, 1 min 25 s od pierwszego alarmu.\n"
        "Ogień: pokój 414A. Ognisk: 1.\n"
        "Pierwsza czujka: pokój 414A. Dym idzie: korytarz KOR-2, korytarz KOR-1, "
        "korytarz KOR-3. Alarm w 4 pomieszczeniach.\n"
        "Nieprzejezdne: korytarz KOR-2; pokój 414A.\n"
        "Zablokowane wyjście: klatka K3.\n"
        "Jedyne drożne wyjście: klatka K2.\n"
        "Brak danych o ludziach."
    )


async def test_writer_can_be_replaced(building: Building, snapshot: SimulationSnapshot) -> None:
    """Miejsce na przyszły LLM: inny „autor” tekstu, te same fakty."""
    advisory = await ReportAdvisor(writer=lambda b, r: "inny tekst").assess(building, snapshot)

    assert advisory.text == "inny tekst"
    assert advisory.situation.rooms_on_fire == ["414A"]


def quiet(building: Building, snapshot: SimulationSnapshot) -> SimulationSnapshot:
    return snapshot.model_copy(
        update={
            "rooms": [RoomState(room_id=r.id) for r in building.rooms],
            "doors": [],
            "detectors": [],
        }
    )


def test_quiet_building_text(building: Building, snapshot: SimulationSnapshot) -> None:
    assert text_for(building, quiet(building, snapshot)) == (
        "INFORMACJA. IV piętro, czujki jeszcze nie zadziałały.\n"
        "Wszystkie wyjścia drożne.\n"
        "Brak danych o ludziach."
    )


async def test_fire_with_free_exits_is_a_warning(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    fire_only = with_rooms(quiet(building, snapshot), **{"414A": {"fire": 0.5}})
    advisory = await ReportAdvisor().assess(building, fire_only)

    assert advisory.priority is Priority.WARNING
    assert advisory.text.startswith("OSTRZEŻENIE.")
    assert "Ogień: pokój 414A. Ognisk: 1." in advisory.text


def test_no_open_exit(building: Building, snapshot: SimulationSnapshot) -> None:
    text = text_for(building, with_rooms(snapshot, K2={"passable": False}))

    assert "Zablokowane wyjścia: klatki K2, K3." in text
    assert "Brak dostępnych wyjść!" in text


def test_long_room_list_is_shortened(building: Building, snapshot: SimulationSnapshot) -> None:
    side_rooms = ["414A", "414B", "416A", "413A", "413B", "415A"]  # wszystkie przy KOR-2
    smoky = with_rooms(snapshot, **{r: {"passable": False} for r in side_rooms})

    assert "Nieprzejezdne: korytarz KOR-2; pokoje 414A, 414B, 416A, 413A i jeszcze 2." in (
        text_for(building, smoky)
    )


def test_kitchen_heat_detector_is_not_smoke_path(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    detectors = [
        s.model_copy(update={"triggered": True, "triggered_at_s": 100.0})
        if s.detector_id == "CZ-KUCHNIA"
        else s
        for s in snapshot.detectors
    ]
    text = text_for(building, snapshot.model_copy(update={"detectors": detectors}))

    assert (
        "Pierwsza czujka: pokój 414A. Dym idzie: korytarz KOR-2, korytarz KOR-1, "
        "korytarz KOR-3. Alarm w 5 pomieszczeniach."
    ) in text


async def test_exit_with_smoky_approach_is_cut_off(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    smoky_hall = with_rooms(snapshot, **{"KOR-1": {"passable": False}})
    report = build_situation_report(building, smoky_hall)
    advisory = await ReportAdvisor().assess(building, smoky_hall)

    assert report.cut_off_exits == ["K2"]
    assert report.open_exits == []
    assert advisory.priority is Priority.CRITICAL
    assert "K2" in advisory.room_ids
    assert "Klatka K2 odcięta – dojście (korytarz KOR-1) nieprzejezdne." in advisory.text
    assert "Brak dostępnych wyjść!" in advisory.text


# ------------------------------------------------------------ pełne IV piętro


@pytest.fixture
def full_floor() -> Building:
    return read_json(CONFIG.building, Building)


def test_vestibule_is_named_from_plan(full_floor: Building) -> None:
    assert room_label(full_floor, "P-414") == "przedpokój 414A/414B"
    assert room_label(full_floor, "KUCHNIA-K3") == "kuchnia przy klatce K3"
    assert grouped(full_floor, ["414A", "P-414"]) == "pokój 414A; przedpokój 414A/414B"


def test_many_vestibules_are_counted(full_floor: Building) -> None:
    rooms = ["KOR-2", "P-414", "414A", "414B", "P-416", "P-415", "P-417", "KOR-3"]
    assert grouped(full_floor, rooms) == "korytarze KOR-2, KOR-3; pokoje 414A, 414B; 4 przedpokoje"

    vestibules = [r.id for r in full_floor.rooms if r.id.startswith("P-")]
    assert grouped(full_floor, vestibules[:5]) == "5 przedpokojów"
    assert grouped(full_floor, vestibules[:22]) == "22 przedpokoje"
