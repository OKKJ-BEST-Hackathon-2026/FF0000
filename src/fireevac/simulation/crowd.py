"""Zachowanie i ruch ludzi (moduł C2)."""

import random
from collections import Counter
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict

from fireevac.contracts.models import (
    Building,
    DetectorState,
    Door,
    Mobility,
    Person,
    PersonStatus,
    Point,
    RoomState,
    Route,
)
from fireevac.simulation.routing import distance, room_center


class PeopleSettings(BaseModel):
    """Sekcja `simulation.people` z config.yaml (tam opisy i wartości)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    delay_no_drills_s: float
    delay_drills_s: float
    delay_spread: float
    alarm_reaction_s: float
    smoke_alert: float
    speed_normal_m_s: float
    speed_reduced_m_s: float
    door_flow_per_m_s: float
    smoke_incapacitating: float
    fire_incapacitating: float


def move_people(
    building: Building,
    people: list[Person],
    rooms: list[RoomState],
    detectors: list[DetectorState],
    routes: list[Route],
    time_s: float,
    drills_done: bool,
    settings: Mapping[str, Any],
) -> list[Person]:
    """Nowy stan osób po chwili `time_s`: kto ucieka, kto uwięziony, kto nieprzytomny."""
    cfg = PeopleSettings.model_validate(settings["people"])
    dt = float(settings["tick_s"])
    state = {r.room_id: r for r in rooms}
    route_by_room = {r.from_room_id: r for r in routes}
    alarms = [d.triggered_at_s for d in detectors if d.triggered_at_s is not None]
    alarm_deadline = min(alarms) + cfg.alarm_reaction_s if alarms else float("inf")

    def reacts(person: Person) -> bool:
        room = state.get(person.room_id)
        if room is not None and room.smoke >= cfg.smoke_alert:
            return True
        return time_s >= min(_reaction_delay(person.id, drills_done, cfg), alarm_deadline)

    def overcome(room_id: str) -> bool:
        room = state.get(room_id)
        return room is not None and (
            room.smoke >= cfg.smoke_incapacitating or room.fire >= cfg.fire_incapacitating
        )

    def can_escape(room_id: str) -> bool:
        """Jest droga bez zagrożeń przed osobą (zagrożenie we własnym pokoju nie zatrzymuje)."""
        route = route_by_room.get(room_id)
        if route is None:
            return False
        return route.safe or all(state[r].passable for r in route.path[1:] if r in state)

    walker = _Walker(building, route_by_room, cfg, dt)
    result = []
    for p in people:
        if p.status in (PersonStatus.EVACUATED, PersonStatus.INCAPACITATED):
            result.append(p)
            continue
        if overcome(p.room_id):
            result.append(p.model_copy(update={"status": PersonStatus.INCAPACITATED}))
            continue
        if p.status == PersonStatus.UNAWARE and reacts(p):
            p = p.model_copy(update={"status": PersonStatus.EVACUATING})
        if p.status in (PersonStatus.EVACUATING, PersonStatus.TRAPPED):
            if can_escape(p.room_id):
                p = walker.walk(p.model_copy(update={"status": PersonStatus.EVACUATING}))
            else:
                p = p.model_copy(update={"status": PersonStatus.TRAPPED})
        result.append(p)
    return result


def _reaction_delay(person_id: str, drills_done: bool, cfg: PeopleSettings) -> float:
    """Czas zwlekania danej osoby; stały dla danego id, więc nie trzeba go zapamiętywać."""
    base = cfg.delay_drills_s if drills_done else cfg.delay_no_drills_s
    jitter = random.Random(person_id).uniform(-cfg.delay_spread, cfg.delay_spread)
    return base * (1 + jitter)


class _Walker:
    """Przesuwa osoby po trasach w jednym ticku i pilnuje przepustowości drzwi."""

    def __init__(
        self, building: Building, routes: dict[str, Route], cfg: PeopleSettings, dt: float
    ):
        self.building = building
        self.routes = routes
        self.cfg = cfg
        self.dt = dt
        self.passed = Counter[str]()  # ile osób przeszło przez drzwi w tym ticku

    def walk(self, person: Person) -> Person:
        speed = (
            self.cfg.speed_reduced_m_s
            if person.mobility == Mobility.REDUCED
            else self.cfg.speed_normal_m_s
        )
        budget_m = speed * self.dt
        room_id = person.room_id
        pos = person.position or room_center(self.building.room(room_id))

        while route := self.routes.get(room_id):
            door = self._door(room_id, route.path[1], pos)
            scale = self._scale(room_id)
            to_door_m = distance(pos, door.position) * scale
            if to_door_m > budget_m:
                pos = _towards(pos, door.position, budget_m / scale)
                break
            budget_m -= to_door_m
            pos = door.position
            if self.passed[door.id] >= self._capacity(door):
                break  # zator: czeka przy drzwiach
            self.passed[door.id] += 1
            room_id = route.path[1]
            if self.building.room(room_id).is_exit:
                return person.model_copy(
                    update={"status": PersonStatus.EVACUATED, "room_id": None, "position": None}
                )
        return person.model_copy(update={"room_id": room_id, "position": pos})

    def _door(self, room_id: str, next_room_id: str, pos: Point) -> Door:
        doors = self.building.doors_between(room_id, next_room_id)
        return min(doors, key=lambda d: distance(pos, d.position))

    def _scale(self, room_id: str) -> float:
        floor_id = self.building.room(room_id).floor_id
        return next(f.meters_per_pixel for f in self.building.floors if f.id == floor_id)

    def _capacity(self, door: Door) -> int:
        return max(1, round(self.cfg.door_flow_per_m_s * door.width_m * self.dt))


def _towards(a: Point, b: Point, step: float) -> Point:
    """Punkt na odcinku a→b w odległości `step` od a (w pikselach)."""
    ratio = step / distance(a, b)
    return Point(x=a.x + (b.x - a.x) * ratio, y=a.y + (b.y - a.y) * ratio)
