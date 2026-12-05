"""Punkt startowy: wczytuje konfigurację, tworzy szynę zdarzeń i łączy moduły.

Uruchomienie: `uv run fireevac` - symulacja całego scenariusza w czasie rzeczywistym
(10 min), potem program kończy pracę. Ctrl+C przerywa wcześniej.
`uv run fireevac --speed 10` - to samo 10 razy szybciej (pokaz).
`uv run fireevac --ticks 3` - krótka próba: 3 stany symulacji i koniec.

Tylko w tym pliku moduły spotykają się ze sobą: budynek (floorplan) trafia do symulacji
(simulation), a jej stany - do agenta, który co `agent.interval_s` sekund czasu pożaru
układa meldunek dla dowódcy.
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

from fireevac.agent.advisor import ReportAdvisor, format_duration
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
    SimulationStatus,
)
from fireevac.floorplan.importer import JsonBuildingLoader
from fireevac.simulation.engine import Engine

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"

log = logging.getLogger("fireevac")


class AppConfig(ContractModel):
    """Zawartość config.yaml. Sekcje modułów sprawdzają same moduły."""

    building: Path
    example_building: Path
    example_snapshot: Path
    scenario: Scenario
    simulation: dict[str, Any] = Field(default_factory=dict)
    agent: dict[str, Any] = Field(default_factory=dict)
    web: dict[str, Any] = Field(default_factory=dict)


def load_config(path: Path = DEFAULT_CONFIG) -> AppConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    base = Path(path).resolve().parent
    for key in ("building", "example_building", "example_snapshot"):
        data[key] = base / data[key]
    return AppConfig.model_validate(data)


def describe(event: Event, tick_s: float = 1.0) -> str:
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
            when = format_duration(p.based_on_tick * tick_s)
            return f"meldunek dla dowódcy ({when} symulacji):\n" + p.text
        case ChatRequest():
            return f"pytanie: {p.text}"
        case ChatResponse():
            return f"odpowiedź: {p.text}"
    return str(event.topic)


async def run(
    config: AppConfig,
    ticks: int | None = None,
    interval_s: float | None = None,
    speed: float = 1.0,
) -> None:
    """Prowadzi symulację krok po kroku i co `agent.interval_s` s czasu pożaru wysyła meldunek.

    ticks: ile stanów nadać (None = do końca scenariusza).
    interval_s: ile prawdziwych sekund czekać między stanami (domyślnie tick_s / speed).
    """
    if speed <= 0:
        raise ValueError("speed musi być większe od zera")
    tick_s = float(config.simulation.get("tick_s", 1.0))
    if interval_s is None:
        interval_s = tick_s / speed

    bus = InMemoryEventBus()

    async def observer(event: Event) -> None:
        # Stany co tick tylko w trybie szczegółowym - w konsoli zostają budynek i meldunki.
        level = logging.DEBUG if event.topic == Topic.SIMULATION_TICK else logging.INFO
        log.log(level, "[%s] od %s → %s", event.topic, event.source, describe(event, tick_s))

    for topic in Topic:
        bus.subscribe(topic, observer)

    building = JsonBuildingLoader().load(config.building)
    await bus.publish(Event(topic=Topic.BUILDING_LOADED, source="floorplan", payload=building))

    engine = Engine()
    snapshot = engine.reset(building, config.scenario, config.simulation)

    # Agent: meldunek od razu, potem co agent.interval_s sekund czasu pożaru i na koniec.
    # Szablon działa natychmiast, więc wywołujemy go tutaj; wolny LLM trzeba by uruchamiać osobno.
    advisor = ReportAdvisor()
    advisory_interval_s = float(config.agent.get("interval_s", 15.0))
    next_advisory_at_s = 0.0

    # Odstępy liczone od zegara, żeby czas obliczeń nie wydłużał pokazu (--speed).
    clock = asyncio.get_running_loop().time
    next_tick_at = clock()
    sent = 0
    try:
        while True:
            finished = snapshot.status is SimulationStatus.FINISHED
            await bus.publish(
                Event(topic=Topic.SIMULATION_TICK, source="simulation", payload=snapshot)
            )
            if snapshot.time_s >= next_advisory_at_s or finished:
                advisory = await advisor.assess(building, snapshot)
                await bus.publish(
                    Event(topic=Topic.AGENT_ADVISORY, source="agent", payload=advisory)
                )
                next_advisory_at_s = snapshot.time_s + advisory_interval_s
            sent += 1
            await bus.drain()
            if finished:
                log.info("Koniec symulacji po %s.", format_duration(snapshot.time_s))
                break
            if ticks is not None and sent >= ticks:
                break
            next_tick_at += interval_s
            await asyncio.sleep(max(0.0, next_tick_at - clock()))
            snapshot = engine.step()
    finally:
        await bus.close()


def positive_float(text: str) -> float:
    value = float(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("musi być większe od zera")
    return value


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="fireevac", description="System wspomagania ewakuacji")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="plik konfiguracji")
    parser.add_argument(
        "--ticks", type=int, default=None, help="ile stanów nadać (domyślnie cały scenariusz)"
    )
    parser.add_argument(
        "--speed",
        type=positive_float,
        default=1.0,
        help="przyspieszenie, np. 10 = 10 min pożaru w 1 min (domyślnie 1, czas rzeczywisty)",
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
        asyncio.run(run(config, ticks=args.ticks, speed=args.speed))
    except KeyboardInterrupt:
        log.info("Zatrzymano.")


if __name__ == "__main__":
    main()
