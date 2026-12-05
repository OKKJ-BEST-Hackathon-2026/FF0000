"""Testy wspólnych kontraktów i przykładowych danych."""

import pytest
from pydantic import ValidationError

from fireevac.contracts.events import Event, Topic
from fireevac.contracts.models import (
    Building,
    ChatRequest,
    Person,
    PersonStatus,
    Route,
    SimulationSnapshot,
    read_json,
)
from fireevac.main import DEFAULT_CONFIG, load_config

CONFIG = load_config(DEFAULT_CONFIG)


@pytest.fixture
def building() -> Building:
    return read_json(CONFIG.example_building, Building)


@pytest.fixture
def snapshot() -> SimulationSnapshot:
    return read_json(CONFIG.example_snapshot, SimulationSnapshot)


def building_data(building: Building) -> dict:
    return building.model_dump(mode="json")


# ------------------------------------------------------------ przykładowe dane


def test_demo_building_is_valid(building: Building) -> None:
    assert len(building.rooms) >= 10
    assert any(r.is_exit for r in building.rooms)
    assert building.room("414A").capacity == 2


def test_example_snapshot_matches_building(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    snapshot.validate_against(building)
    assert any(s.fire > 0 for s in snapshot.rooms)


def test_config_scenario_matches_building(building: Building) -> None:
    CONFIG.scenario.validate_against(building)


# ------------------------------------------------------------ walidacja budynku


def test_door_to_unknown_room_is_rejected(building: Building) -> None:
    data = building_data(building)
    data["doors"][0]["room_ids"] = ["414A", "NIE-MA"]
    with pytest.raises(ValidationError, match="nieistniejącego pomieszczenia NIE-MA"):
        Building.model_validate(data)


def test_duplicate_room_id_is_rejected(building: Building) -> None:
    data = building_data(building)
    data["rooms"].append(data["rooms"][0])
    with pytest.raises(ValidationError, match="Powtórzone identyfikatory"):
        Building.model_validate(data)


def test_building_without_exit_is_rejected(building: Building) -> None:
    data = building_data(building)
    for room in data["rooms"]:
        room["is_exit"] = False
    with pytest.raises(ValidationError, match="nie ma żadnego wyjścia"):
        Building.model_validate(data)


def test_unknown_field_is_rejected(building: Building) -> None:
    data = building_data(building)
    data["rooms"][0]["capasity"] = 2  # literówka
    with pytest.raises(ValidationError):
        Building.model_validate(data)


def test_models_are_immutable(building: Building) -> None:
    with pytest.raises(ValidationError):
        building.name = "inna nazwa"


# ------------------------------------------------------------ walidacja stanu


def test_evacuated_person_has_no_room() -> None:
    with pytest.raises(ValidationError):
        Person(id="P1", room_id="414A", status=PersonStatus.EVACUATED)
    with pytest.raises(ValidationError):
        Person(id="P1", room_id=None, status=PersonStatus.TRAPPED)


def test_route_must_start_and_end_correctly() -> None:
    with pytest.raises(ValidationError):
        Route(from_room_id="414A", path=["KOR-2", "K2"], exit_room_id="K2", length_m=5, safe=True)


def test_snapshot_with_unknown_room_is_rejected(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    broken = snapshot.model_copy(
        update={"people": [Person(id="X", room_id="NIE-MA", status=PersonStatus.TRAPPED)]}
    )
    with pytest.raises(ValueError, match="NIE-MA"):
        broken.validate_against(building)


def test_route_without_passage_is_rejected(
    building: Building, snapshot: SimulationSnapshot
) -> None:
    jump = Route(from_room_id="415B", path=["415B", "K2"], exit_room_id="K2", length_m=1, safe=True)
    broken = snapshot.model_copy(update={"routes": [jump]})
    with pytest.raises(ValueError, match="brak przejścia"):
        broken.validate_against(building)


# ------------------------------------------------------------ zdarzenia


def test_event_rejects_payload_of_wrong_type(building: Building) -> None:
    with pytest.raises(ValidationError, match="wymaga danych typu SimulationSnapshot"):
        Event(topic=Topic.SIMULATION_TICK, source="test", payload=building)


def test_event_json_round_trip(snapshot: SimulationSnapshot) -> None:
    event = Event(topic=Topic.SIMULATION_TICK, source="test", payload=snapshot)
    restored = Event.model_validate_json(event.model_dump_json())
    assert restored == event
    assert isinstance(restored.payload, SimulationSnapshot)


def test_chat_event_round_trip() -> None:
    event = Event(topic=Topic.CHAT_REQUEST, source="web", payload=ChatRequest(text="Ilu ludzi?"))
    assert Event.model_validate_json(event.model_dump_json()) == event
