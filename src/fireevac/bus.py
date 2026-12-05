"""Szyna zdarzeń w pamięci procesu - "radio na wspólnym kanale" dla modułów.

Moduł nadaje zdarzenie (`publish`), a moduły zainteresowane danym tematem je odbierają
(`subscribe`). Każdy odbiorca ma własną kolejkę i obsługuje zdarzenia po kolei, więc:
- nadawca nigdy nie czeka na odbiorców,
- kolejność zdarzeń dla danego odbiorcy jest zachowana,
- błąd lub powolność jednego odbiorcy nie wpływa na pozostałych.

Nie wymaga żadnych dodatkowych usług. W przyszłości (np. instancja zapasowa) można ją
podmienić na wersję sieciową o tym samym interfejsie (`contracts.ports.EventBus`).
Ten plik zmienia tylko koordynator (osoba A) - patrz context.md.
"""

import asyncio
import contextlib
import logging
from collections import defaultdict

from fireevac.contracts.events import Event, Topic
from fireevac.contracts.ports import Handler, Unsubscribe

log = logging.getLogger(__name__)


class _Subscription:
    def __init__(self, topic: Topic, handler: Handler) -> None:
        self.topic = topic
        self.handler = handler
        self.queue: asyncio.Queue[Event] = asyncio.Queue()
        self.task: asyncio.Task[None] | None = None
        self.pending = 0  # zdarzenia przyjęte, a jeszcze nieobsłużone

    def deliver(self, event: Event) -> None:
        if self.task is None:
            self.task = asyncio.get_running_loop().create_task(self._run())
        self.pending += 1
        self.queue.put_nowait(event)

    async def _run(self) -> None:
        while True:
            event = await self.queue.get()
            try:
                await self.handler(event)
            except Exception:
                name = getattr(self.handler, "__qualname__", repr(self.handler))
                log.exception("Błąd odbiorcy %s przy zdarzeniu %s", name, event.topic)
            finally:
                self.pending -= 1
                self.queue.task_done()

    async def stop(self) -> None:
        if self.task is not None:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None


class InMemoryEventBus:
    """Implementacja interfejsu `EventBus` działająca w jednym procesie."""

    def __init__(self) -> None:
        self._subscriptions: dict[Topic, list[_Subscription]] = defaultdict(list)

    def subscribe(self, topic: Topic, handler: Handler) -> Unsubscribe:
        subscription = _Subscription(Topic(topic), handler)
        self._subscriptions[subscription.topic].append(subscription)

        def unsubscribe() -> None:
            if subscription in self._subscriptions[subscription.topic]:
                self._subscriptions[subscription.topic].remove(subscription)
                if subscription.task is not None:
                    subscription.task.cancel()

        return unsubscribe

    async def publish(self, event: Event) -> None:
        if not isinstance(event, Event):
            raise TypeError(f"Na szynę można nadawać tylko Event, a nie {type(event).__name__}")
        for subscription in list(self._subscriptions[event.topic]):
            subscription.deliver(event)

    async def drain(self) -> None:
        """Czeka, aż wszystkie nadane zdarzenia zostaną obsłużone (przydatne w testach)."""
        while True:
            busy = [s for s in self._all() if s.pending]
            if not busy:
                return
            await asyncio.gather(*(s.queue.join() for s in busy))

    async def close(self) -> None:
        """Zatrzymuje wszystkich odbiorców (przy wyłączaniu programu)."""
        for subscription in self._all():
            await subscription.stop()
        self._subscriptions.clear()

    def _all(self) -> list[_Subscription]:
        return [s for subs in self._subscriptions.values() for s in subs]
