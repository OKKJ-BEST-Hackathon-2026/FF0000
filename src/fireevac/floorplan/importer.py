"""Wczytywanie opisu budynku z pliku JSON (interfejs BuildingLoader)."""

from pathlib import Path

from fireevac.contracts.models import Building, read_json


class JsonBuildingLoader:
    """Wczytuje plik building.json i sprawdza go względem wspólnych kontraktów."""

    def load(self, path: Path) -> Building:
        return read_json(path, Building)
