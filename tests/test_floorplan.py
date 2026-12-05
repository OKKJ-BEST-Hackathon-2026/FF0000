"""Testy modułu floorplan (czytnik budynku)."""

from pathlib import Path

import pytest

from fireevac.contracts.models import Building
from fireevac.contracts.ports import BuildingLoader
from fireevac.floorplan.importer import JsonBuildingLoader

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"


def test_loader_matches_interface() -> None:
    assert isinstance(JsonBuildingLoader(), BuildingLoader)


@pytest.mark.parametrize("name", ["building.json", "building2.json"])
def test_loader_reads_demo_building(name: str) -> None:
    building = JsonBuildingLoader().load(DEMO / name)
    assert isinstance(building, Building)
    assert any(room.is_exit for room in building.rooms)
