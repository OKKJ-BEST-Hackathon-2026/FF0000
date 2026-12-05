"""Punkt startowy: wczytuje konfigurację, tworzy szynę zdarzeń i łączy moduły.

Uruchomienie: `uv run fireevac` (Ctrl+C kończy).
`uv run fireevac --ticks 3` nadaje 3 stany i kończy.

Na etapie fundamentu modułów jeszcze nie ma, więc zamiast symulacji nadawany jest
przykładowy stan z `example_snapshot`, a obserwator wypisuje zdarzenia w konsoli.
Kiedy powstaną moduły, osoba A podłączy je tutaj (tylko w tym pliku moduły spotykają się ze sobą).
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import Field

from fireevac.agent.advisor import ReportAdvisor
from fireevac.bus import InMemoryEventBus
from fireevac.contracts.events import Event, Topic
from fireevac.contracts.models import (
    Advisory,
    Building,
    ChatRequest,
    ChatResponse,
    ContractModel,
    Scenario,
    SimulationSnapshot,
    read_json,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"

log = logging.getLogger("fireevac")


class AppConfig(ContractModel):
    """Zawartość config.yaml. Sekcje modułów sprawdzają same moduły."""

    building: Path
    example_snapshot: Path
    scenario: Scenario
    simulation: dict[str, Any] = Field(default_factory=dict)
    agent: dict[str, Any] = Field(default_factory=dict)
    web: dict[str, Any] = Field(default_factory=dict)


def load_config(path: Path = DEFAULT_CONFIG) -> AppConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    base = Path(path).resolve().parent
    for key in ("building", "example_snapshot"):
        data[key] = base / data[key]
    return AppConfig.model_validate(data)


def describe(event: Event) -> str:
    """Krótki, czytelny opis zdarzenia do konsoli."""
    p = event.payload
    match p:
        case Building():
            return (
                f"budynek „{p.name}”: {len(p.rooms)} pomieszczeń, "
                f"{len(p.doors)} przejść, {len(p.detectors)} czujek"
            )
        case SimulationSnapshot():
            on_fire = ", ".join(s.room_id for s in p.rooms if s.fire > 0) or "brak"
            inside = sum(1 for person in p.people if person.room_id is not None)
            return (
                f"stan po {p.time_s:.0f} s (tick {p.tick}): ogień w {on_fire}, "
                f"osób w budynku: {inside}"
            )
        case Advisory():
            return "meldunek dla dowódcy:\n" + p.text
        case ChatRequest():
            return f"pytanie: {p.text}"
        case ChatResponse():
            return f"odpowiedź: {p.text}"
    return str(event.topic)


async def run(config: AppConfig, ticks: int | None = None, interval_s: float | None = None) -> None:
    bus = InMemoryEventBus()

    async def observer(event: Event) -> None:
        log.info("[%s] od %s → %s", event.topic, event.source, describe(event))

    for topic in Topic:
        bus.subscribe(topic, observer)

    building = read_json(config.building, Building)
    config.scenario.validate_against(building)
    await bus.publish(Event(topic=Topic.BUILDING_LOADED, source="main", payload=building))

    # Tymczasowo, dopóki nie ma modułu symulacji: nadajemy przykładowy stan.
    snapshot = read_json(config.example_snapshot, SimulationSnapshot)
    snapshot.validate_against(building)
    if interval_s is None:
        interval_s = float(config.simulation.get("tick_s", 1.0))

    # Agent: meldunek z najnowszego stanu co agent.interval_s (pierwszy od razu).
    # Szablon działa natychmiast, więc wywołujemy go tutaj; wolny LLM trzeba by uruchamiać osobno.
    advisor = ReportAdvisor()
    advisory_interval_s = float(config.agent.get("interval_s", 15.0))
    clock = asyncio.get_running_loop().time
    last_advisory_at: float | None = None

    sent = 0
    try:
        while ticks is None or sent < ticks:
            await bus.publish(
                Event(topic=Topic.SIMULATION_TICK, source="example", payload=snapshot)
            )
            if last_advisory_at is None or clock() - last_advisory_at >= advisory_interval_s:
                advisory = await advisor.assess(building, snapshot)
                await bus.publish(
                    Event(topic=Topic.AGENT_ADVISORY, source="agent", payload=advisory)
                )
                last_advisory_at = clock()
            sent += 1
            await bus.drain()
            await asyncio.sleep(interval_s)
    finally:
        await bus.close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="fireevac", description="System wspomagania ewakuacji")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="plik konfiguracji")
    parser.add_argument(
        "--ticks", type=int, default=None, help="ile stanów nadać (domyślnie bez końca)"
    )
    args = parser.parse_args(argv)

    # Komunikaty na zwykłe wyjście (stdout), żeby PowerShell nie pokazywał ich na czerwono.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )
    load_dotenv(PROJECT_ROOT / ".env")
    config = load_config(args.config)
    log.info("Konfiguracja wczytana: scenariusz „%s”", config.scenario.name)
    try:
        asyncio.run(run(config, ticks=args.ticks))
    except KeyboardInterrupt:
        log.info("Zatrzymano.")


if __name__ == "__main__":
    main()
