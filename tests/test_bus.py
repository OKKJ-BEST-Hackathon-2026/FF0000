"""Testy szyny zdarzeń i uruchomienia całości."""

import asyncio
import logging

import pytest

from fireevac.bus import InMemoryEventBus
from fireevac.contracts.events import Event, Topic
from fireevac.contracts.models import ChatRequest
from fireevac.contracts.ports import EventBus
from fireevac.main import DEFAULT_CONFIG, load_config, run


def chat(text: str) -> Event:
    return Event(topic=Topic.CHAT_REQUEST, source="test", payload=ChatRequest(text=text))


async def test_bus_implements_interface() -> None:
    assert isinstance(InMemoryEventBus(), EventBus)


async def test_delivers_only_subscribed_topic() -> None:
    bus = InMemoryEventBus()
    chats: list[str] = []
    ticks: list[Event] = []

    async def on_chat(event: Event) -> None:
        chats.append(event.payload.text)

    async def on_tick(event: Event) -> None:
        ticks.append(event)

    bus.subscribe(Topic.CHAT_REQUEST, on_chat)
    bus.subscribe(Topic.SIMULATION_TICK, on_tick)
    await bus.publish(chat("a"))
    await bus.drain()
    assert chats == ["a"] and ticks == []
    await bus.close()


async def test_keeps_order() -> None:
    bus = InMemoryEventBus()
    received: list[str] = []

    async def handler(event: Event) -> None:
        await asyncio.sleep(0)
        received.append(event.payload.text)

    bus.subscribe(Topic.CHAT_REQUEST, handler)
    for text in "abcde":
        await bus.publish(chat(text))
    await bus.drain()
    assert received == list("abcde")
    await bus.close()


async def test_failing_handler_does_not_affect_others(caplog: pytest.LogCaptureFixture) -> None:
    bus = InMemoryEventBus()
    received: list[str] = []

    async def broken(event: Event) -> None:
        raise RuntimeError("awaria")

    async def healthy(event: Event) -> None:
        received.append(event.payload.text)

    bus.subscribe(Topic.CHAT_REQUEST, broken)
    bus.subscribe(Topic.CHAT_REQUEST, healthy)
    with caplog.at_level(logging.ERROR):
        await bus.publish(chat("1"))
        await bus.publish(chat("2"))
        await bus.drain()
    assert received == ["1", "2"]
    assert "Błąd odbiorcy" in caplog.text
    await bus.close()


async def test_slow_handler_does_not_block_publisher() -> None:
    bus = InMemoryEventBus()
    release = asyncio.Event()
    received: list[str] = []

    async def slow(event: Event) -> None:
        await release.wait()
        received.append(event.payload.text)

    bus.subscribe(Topic.CHAT_REQUEST, slow)
    await asyncio.wait_for(bus.publish(chat("x")), timeout=0.5)  # nadawca nie czeka
    assert received == []
    release.set()
    await bus.drain()
    assert received == ["x"]
    await bus.close()


async def test_unsubscribe_stops_delivery() -> None:
    bus = InMemoryEventBus()
    received: list[str] = []

    async def handler(event: Event) -> None:
        received.append(event.payload.text)

    unsubscribe = bus.subscribe(Topic.CHAT_REQUEST, handler)
    await bus.publish(chat("przed"))
    await bus.drain()
    unsubscribe()
    await bus.publish(chat("po"))
    await bus.drain()
    assert received == ["przed"]
    await bus.close()


async def test_publish_rejects_non_event() -> None:
    with pytest.raises(TypeError):
        await InMemoryEventBus().publish("to nie jest zdarzenie")  # type: ignore[arg-type]


async def test_main_runs_simulation_on_full_floor(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG, logger="fireevac"):
        await run(load_config(DEFAULT_CONFIG), ticks=2, interval_s=0)

    assert "[building.loaded]" in caplog.text
    assert "145 pomieszczeń" in caplog.text  # pełne IV piętro, nie fragment
    assert caplog.text.count("[simulation.tick]") == 2
    assert "ogień w 414A" in caplog.text
    assert caplog.text.count("[agent.advisory]") == 1  # meldunek od razu na starcie
    # W konsoli (poziom INFO) nie ma stanów z każdej sekundy - tylko budynek i meldunki.
    ticks_on_console = [
        r for r in caplog.records if r.levelno >= logging.INFO and "simulation.tick" in r.message
    ]
    assert ticks_on_console == []


async def test_main_reports_every_interval_and_stops_at_end(
    caplog: pytest.LogCaptureFixture,
) -> None:
    config = load_config(DEFAULT_CONFIG)
    short = config.model_copy(
        update={"scenario": config.scenario.model_copy(update={"duration_s": 40.0})}
    )
    with caplog.at_level(logging.INFO, logger="fireevac"):
        await run(short, interval_s=0)

    # Meldunki co 15 s czasu pożaru: 0, 15, 30 i końcowy po 40 s.
    assert caplog.text.count("[agent.advisory]") == 4
    assert "meldunek dla dowódcy (30 s symulacji)" in caplog.text
    assert "meldunek dla dowódcy (40 s symulacji)" in caplog.text
    assert "Koniec symulacji po 40 s." in caplog.text


async def test_speed_must_be_positive() -> None:
    with pytest.raises(ValueError):
        await run(load_config(DEFAULT_CONFIG), ticks=1, speed=0)
