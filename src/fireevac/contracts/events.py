"""Zdarzenia na szynie: tematy, typ danych dla każdego tematu i koperta zdarzenia.

Ten plik zmienia tylko koordynator (osoba A) - patrz context.md.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import Field, model_validator

from .models import (
    Advisory,
    Building,
    ChatRequest,
    ChatResponse,
    ContractModel,
    SimulationSnapshot,
    new_id,
    utc_now,
)


class Topic(StrEnum):
    BUILDING_LOADED = "building.loaded"  # nadawca: floorplan / main
    SIMULATION_TICK = "simulation.tick"  # nadawca: symulacja - pełny snapshot
    AGENT_ADVISORY = "agent.advisory"  # nadawca: agent - meldunek dla dowódcy
    CHAT_REQUEST = "chat.request"  # nadawca: web - pytanie dowódcy
    CHAT_RESPONSE = "chat.response"  # nadawca: agent - odpowiedź


TOPIC_PAYLOADS: dict[Topic, type[ContractModel]] = {
    Topic.BUILDING_LOADED: Building,
    Topic.SIMULATION_TICK: SimulationSnapshot,
    Topic.AGENT_ADVISORY: Advisory,
    Topic.CHAT_REQUEST: ChatRequest,
    Topic.CHAT_RESPONSE: ChatResponse,
}

Payload = Building | SimulationSnapshot | Advisory | ChatRequest | ChatResponse


class Event(ContractModel):
    """Koperta zdarzenia. Da się ją zapisać do JSON (przyszła szyna sieciowa / failover)."""

    id: str = Field(default_factory=new_id)
    topic: Topic
    source: str = Field(min_length=1)  # nazwa modułu nadawcy, np. "simulation"
    created_at: datetime = Field(default_factory=utc_now)
    payload: Payload

    @model_validator(mode="before")
    @classmethod
    def _parse_payload_by_topic(cls, data: Any) -> Any:
        # Przy odczycie z JSON typ danych wynika z tematu.
        if isinstance(data, dict) and isinstance(data.get("payload"), dict):
            try:
                model = TOPIC_PAYLOADS[Topic(data.get("topic"))]
            except ValueError:
                return data
            data = {**data, "payload": model.model_validate(data["payload"])}
        return data

    @model_validator(mode="after")
    def _payload_matches_topic(self) -> "Event":
        expected = TOPIC_PAYLOADS[self.topic]
        if type(self.payload) is not expected:
            raise ValueError(
                f"Temat {self.topic} wymaga danych typu {expected.__name__}, "
                f"a otrzymano {type(self.payload).__name__}"
            )
        return self
