"""Testy modułu C2: drogi ewakuacji i ruch ludzi."""

import pytest

from fireevac.contracts.models import Building, SimulationSnapshot, read_json
from fireevac.main import DEFAULT_CONFIG, load_config
from fireevac.simulation.routing import compute_routes

CONFIG = load_config(DEFAULT_CONFIG)


@pytest.fixture
def building() -> Building:
    return read_json(CONFIG.building, Building)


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
