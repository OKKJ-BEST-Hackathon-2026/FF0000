"""Silnik synchroniczny symulacji, zgodny z kontraktem SimulationEngine."""

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from fireevac.contracts.models import (
    Building,
    PeopleGroup,
    Person,
    PersonStatus,
    Point,
    Scenario,
    SimulationSnapshot,
    SimulationStatus,
)

from . import crowd, routing
from .detectors import update_detectors
from .hazards import FireSettings, SmokeSettings, advance_hazards, initial_hazards


class SimulationSettings(BaseModel):
    """Walidujemy tylko ustawienia C1; ustawienia C2 przekazujemy dalej."""

    model_config = ConfigDict(extra="ignore", frozen=True, allow_inf_nan=False)

    tick_s: float = Field(default=1.0, gt=0)
    fire: FireSettings = Field(default_factory=FireSettings)
    smoke: SmokeSettings = Field(default_factory=SmokeSettings)

    @model_validator(mode="after")
    def _temperature_thresholds(self) -> "SimulationSettings":
        if self.fire.heat_detector_threshold_c <= self.fire.ambient_temperature_c:
            raise ValueError("Próg czujki ciepła musi przekraczać temperaturę otoczenia")
        if self.fire.impassable_temperature_c <= self.fire.ambient_temperature_c:
            raise ValueError("Próg nieprzejezdności musi przekraczać temperaturę otoczenia")
        return self


def _initial_people(building: Building, scenario: Scenario) -> list[Person]:
    groups = scenario.people or [
        PeopleGroup(room_id=r.id, count=r.capacity) for r in building.rooms if r.capacity > 0
    ]
    people = []
    for group in groups:
        outline = building.room(group.room_id).outline
        position = Point(
            x=sum(p.x for p in outline) / len(outline),
            y=sum(p.y for p in outline) / len(outline),
        )
        for _ in range(group.count):
            people.append(Person(
                id=f"P-{len(people) + 1:04d}",
                room_id=group.room_id,
                position=position,
                status=PersonStatus.UNAWARE,
                mobility=group.mobility,
            ))
    return people


class Engine:
    """Reset zwraca t=0; step zwraca pełną stopklatkę po kolejnym ticku.

    Robocze sygnatury integracyjne do potwierdzenia z C2 (argumenty nazwane):
    compute_routes(building, rooms, doors, settings) -> list[Route]
    move_people(building, scenario, people, rooms, doors, detectors, routes,
                time_s, dt_s, settings) -> list[Person]
    settings to pełna sekcja simulation; time_s to czas końca kroku.
    Gdy funkcji C2 jeszcze nie ma, trasy są puste, ludzie pozostają na miejscu.
    Nie ukrywamy błędów gotowych funkcji C2. Main i szyna pozostają po stronie A.
    """

    def __init__(self) -> None:
        self._snapshot: SimulationSnapshot | None = None

    def reset(
        self, building: Building, scenario: Scenario, settings: Mapping[str, Any],
    ) -> SimulationSnapshot:
        scenario.validate_against(building)
        config = SimulationSettings.model_validate(settings)
        rooms, doors = initial_hazards(building, scenario, config.fire, config.smoke)
        detectors = update_detectors(building, rooms, [], 0.0, config.fire, config.smoke)
        people = _initial_people(building, scenario)
        compute_routes = getattr(routing, "compute_routes", None)
        routes = [] if compute_routes is None else compute_routes(
            building=building, rooms=rooms, doors=doors, settings=settings,
        )
        snapshot = SimulationSnapshot(
            building_id=building.id, tick=0, time_s=0.0, rooms=rooms, doors=doors,
            detectors=detectors, people=people, routes=routes,
        )
        snapshot.validate_against(building)
        self._building = building
        self._scenario = scenario
        self._config = config
        self._settings = dict(settings)
        self._snapshot = snapshot
        return snapshot.model_copy(deep=True)

    def step(self) -> SimulationSnapshot:
        if self._snapshot is None:
            raise RuntimeError("Najpierw wywołaj Engine.reset()")
        previous = self._snapshot
        if previous.status == SimulationStatus.FINISHED:
            return previous.model_copy(deep=True)

        config = self._config
        building = self._building
        scenario = self._scenario
        # Czas wynika z numeru ticku, bez kumulacji błędów dodawania tick_s.
        time_s = min(scenario.duration_s, (previous.tick + 1) * config.tick_s)
        dt_s = time_s - previous.time_s
        rooms, doors = previous.rooms, previous.doors
        detectors = previous.detectors
        # Krótsze kroki wewnętrzne zachowują kolejność rozwoju także przy tick_s > 1.
        current = previous.time_s
        while current < time_s:
            next_time = min(current + 1.0, time_s)
            rooms = advance_hazards(building, rooms, doors, next_time - current,
                                    config.fire, config.smoke)
            detectors = update_detectors(building, rooms, detectors, next_time,
                                         config.fire, config.smoke)
            current = next_time

        compute_routes = getattr(routing, "compute_routes", None)
        routes = [] if compute_routes is None else compute_routes(
            building=building, rooms=rooms, doors=doors, settings=self._settings,
        )
        move_people = getattr(crowd, "move_people", None)
        people = previous.people
        # Jeśli brak jeszcze tras, również nie uruchamiamy ruchu C2.
        if move_people is not None and compute_routes is not None:
            people = move_people(
                building=building, scenario=scenario, people=previous.people,
                rooms=rooms, doors=doors, detectors=detectors, routes=routes,
                time_s=time_s, dt_s=dt_s, settings=self._settings,
            )
        snapshot = SimulationSnapshot(
            building_id=building.id, tick=previous.tick + 1, time_s=time_s,
            status=(SimulationStatus.FINISHED if time_s >= scenario.duration_s
                    else SimulationStatus.RUNNING),
            rooms=rooms, doors=doors, detectors=detectors, people=people, routes=routes,
        )
        snapshot.validate_against(building)
        self._snapshot = snapshot
        return snapshot.model_copy(deep=True)
