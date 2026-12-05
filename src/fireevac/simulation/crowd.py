"""Zachowanie i ruch ludzi (moduł C2)."""

import random
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict

from fireevac.contracts.models import (
    Building,
    DetectorState,
    Person,
    PersonStatus,
    RoomState,
    Route,
)


class PeopleSettings(BaseModel):
    """Sekcja `simulation.people` z config.yaml (tam opisy i wartości)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    delay_no_drills_s: float
    delay_drills_s: float
    delay_spread: float
    alarm_reaction_s: float
    smoke_alert: float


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
    """Zwraca nowy stan osób po chwili `time_s`. Na razie tylko początek ewakuacji."""
    cfg = PeopleSettings.model_validate(settings["people"])
    smoke = {r.room_id: r.smoke for r in rooms}
    alarms = [d.triggered_at_s for d in detectors if d.triggered_at_s is not None]
    alarm_deadline = min(alarms) + cfg.alarm_reaction_s if alarms else float("inf")

    def reacts(person: Person) -> bool:
        if smoke.get(person.room_id, 0.0) >= cfg.smoke_alert:
            return True
        return time_s >= min(_reaction_delay(person.id, drills_done, cfg), alarm_deadline)

    return [
        p.model_copy(update={"status": PersonStatus.EVACUATING})
        if p.status == PersonStatus.UNAWARE and reacts(p)
        else p
        for p in people
    ]


def _reaction_delay(person_id: str, drills_done: bool, cfg: PeopleSettings) -> float:
    """Czas zwlekania danej osoby; stały dla danego id, więc nie trzeba go zapamiętywać."""
    base = cfg.delay_drills_s if drills_done else cfg.delay_no_drills_s
    jitter = random.Random(person_id).uniform(-cfg.delay_spread, cfg.delay_spread)
    return base * (1 + jitter)
