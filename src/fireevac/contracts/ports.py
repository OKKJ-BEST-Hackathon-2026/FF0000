"""Interfejsy modułów: co każdy moduł musi udostępnić, żeby main.py mógł je połączyć.

Moduły implementują te interfejsy, ale nie importują siebie nawzajem.
Ten plik zmienia tylko koordynator (osoba A) - patrz context.md.
"""

from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from .events import Event, Topic
from .models import Advisory, Building, ChatRequest, ChatResponse, Scenario, SimulationSnapshot

Handler = Callable[[Event], Awaitable[None]]
"""Funkcja obsługująca zdarzenie. Ma być szybka - dłuższą pracę uruchamiaj we własnym zadaniu."""

Unsubscribe = Callable[[], None]


@runtime_checkable
class EventBus(Protocol):
    """Szyna zdarzeń (implementacja: fireevac.bus.InMemoryEventBus)."""

    async def publish(self, event: Event) -> None: ...

    def subscribe(self, topic: Topic, handler: Handler) -> Unsubscribe: ...


@runtime_checkable
class BuildingLoader(Protocol):
    """Moduł 1a (floorplan): zamienia plan (JSON lub PNG) na model budynku."""

    def load(self, path: Path) -> Building: ...


@runtime_checkable
class SimulationEngine(Protocol):
    """Moduł 2 (simulation). Logika synchroniczna - pętlę czasu prowadzi main.py."""

    def reset(
        self, building: Building, scenario: Scenario, settings: Mapping[str, Any]
    ) -> SimulationSnapshot:
        """Przygotowuje symulację; `settings` to sekcja `simulation` z config.yaml."""
        ...

    def step(self) -> SimulationSnapshot:
        """Przesuwa symulację o jeden krok czasu i zwraca nowy stan."""
        ...


@runtime_checkable
class Advisor(Protocol):
    """Moduł 3 (agent). Asynchroniczny, bo korzysta z LLM."""

    async def assess(self, building: Building, snapshot: SimulationSnapshot) -> Advisory:
        """Meldunek dla dowódcy na podstawie najnowszego stanu."""
        ...

    async def answer(
        self, building: Building, snapshot: SimulationSnapshot | None, request: ChatRequest
    ) -> ChatResponse:
        """Odpowiedź na pytanie dowódcy."""
        ...
