"""Agent dla dowódcy: meldunek z faktów (situation.py) ułożony szablonem jak przez radio.

Tekst układa wymienna funkcja `writer` (domyślnie szablon `render_report`). Gdy zespół
zdecyduje się na LLM, wystarczy podać inny `writer` (llm.py, prompts.py), a szablon
zostanie zapasem działającym bez internetu.
"""

from collections.abc import Callable

from fireevac.contracts.models import (
    Advisory,
    Building,
    ChatRequest,
    ChatResponse,
    Priority,
    RoomId,
    RoomKind,
    SimulationSnapshot,
    SituationReport,
)

from .situation import build_situation_report

ReportWriter = Callable[[Building, SituationReport], str]

KIND_WORDS = {
    RoomKind.ROOM: "pokój",
    RoomKind.CORRIDOR: "korytarz",
    RoomKind.STAIRWELL: "klatka",
    RoomKind.KITCHEN: "kuchnia",
    RoomKind.BATHROOM: "łazienka",
    RoomKind.STORAGE: "magazyn",
    RoomKind.TECHNICAL: "pomieszczenie techniczne",
    RoomKind.OTHER: "pomieszczenie",
}

PRIORITY_WORDS = {
    Priority.CRITICAL: "KRYTYCZNE",
    Priority.WARNING: "OSTRZEŻENIE",
    Priority.INFO: "INFORMACJA",
}


class ReportAdvisor:
    """Implementacja interfejsu `Advisor` (contracts/ports.py)."""

    def __init__(self, writer: ReportWriter | None = None) -> None:
        self._writer = writer or render_report

    async def assess(self, building: Building, snapshot: SimulationSnapshot) -> Advisory:
        report = build_situation_report(building, snapshot)
        return Advisory(
            based_on_tick=snapshot.tick,
            priority=report_priority(building, report),
            title=report_title(building, report),
            text=self._writer(building, report),
            room_ids=list(
                dict.fromkeys(report.rooms_on_fire + report.impassable_rooms + report.blocked_exits)
            ),
            situation=report,
        )

    async def answer(
        self, building: Building, snapshot: SimulationSnapshot | None, request: ChatRequest
    ) -> ChatResponse:
        raise NotImplementedError("Pytania dowódcy (czat) są wstrzymane do decyzji zespołu")


def report_priority(building: Building, report: SituationReport) -> Priority:
    """Krytyczne: zablokowane wyjście, brak drożnego wyjścia albo nieprzejezdna droga
    ewakuacyjna. Ostrzeżenie: ogień lub nieprzejezdne pomieszczenie. Inaczej: informacja."""
    escape_kinds = {RoomKind.CORRIDOR, RoomKind.STAIRWELL}
    if (
        report.blocked_exits
        or not report.open_exits
        or any(building.room(r).kind in escape_kinds for r in report.impassable_rooms)
    ):
        return Priority.CRITICAL
    if report.rooms_on_fire or report.impassable_rooms:
        return Priority.WARNING
    return Priority.INFO


def report_title(building: Building, report: SituationReport) -> str:
    if report.rooms_on_fire:
        return "Pożar: " + _labels(building, report.rooms_on_fire)
    if report.impassable_rooms:
        return "Zadymienie: " + _labels(building, report.impassable_rooms)
    if report.seconds_since_first_alarm is not None:
        return "Alarm SSP"
    return "Brak zagrożenia"


def render_report(building: Building, report: SituationReport) -> str:
    """Szablon meldunku: zawsze ta sama kolejność, puste linie pomijane."""
    header = PRIORITY_WORDS[report_priority(building, report)] + "."
    if len(building.floors) == 1:
        header += f" {building.floors[0].name},"
    if report.seconds_since_first_alarm is None:
        header += " czujki jeszcze nie zadziałały."
    else:
        header += f" {_duration(report.seconds_since_first_alarm)} od pierwszego alarmu."
    lines = [header]

    if report.rooms_on_fire:
        lines.append(
            f"Ogień: {_labels(building, report.rooms_on_fire)}. Ognisk: {report.fire_seats}."
        )
    if len(report.alarm_order_room_ids) == 1:
        lines.append(f"Pierwsza czujka: {_labels(building, report.alarm_order_room_ids)}.")
    elif report.alarm_order_room_ids:
        lines.append(f"Kierunek dymu: {_labels(building, report.alarm_order_room_ids)}.")
    if report.impassable_rooms:
        lines.append(f"Nieprzejezdne: {_impassable(building, report.impassable_rooms)}.")

    if report.blocked_exits:
        lines.append(f"Zablokowane wyjścia: {_labels(building, report.blocked_exits)}.")
    if not report.open_exits:
        lines.append("Brak drożnych wyjść!")
    elif len(report.open_exits) == 1 and report.blocked_exits:
        lines.append(f"Jedyne drożne wyjście: {_labels(building, report.open_exits)}.")
    elif report.blocked_exits:
        lines.append(f"Drożne wyjścia: {_labels(building, report.open_exits)}.")
    else:
        lines.append("Wszystkie wyjścia drożne.")

    lines.append("Brak danych o ludziach.")
    return "\n".join(lines)


def room_label(building: Building, room_id: RoomId) -> str:
    """Nazwa pod radio: rodzaj + numer, np. „pokój 414A”, „korytarz KOR-2”, „kuchnia”."""
    word = KIND_WORDS[building.room(room_id).kind]
    return word if room_id.lower() == word else f"{word} {room_id}"


def _labels(building: Building, room_ids: list[RoomId]) -> str:
    return ", ".join(room_label(building, r) for r in room_ids)


def _impassable(building: Building, room_ids: list[RoomId]) -> str:
    """Nieprzejezdny korytarz razem ze wszystkimi (min. 2) pomieszczeniami przy nim
    zastępuje ich wyliczanie: „korytarz KOR-2 i wszystkie pomieszczenia przy nim (6)”."""
    impassable = set(room_ids)
    covered: set[RoomId] = set()
    parts: list[str] = []
    for room_id in room_ids:
        if building.room(room_id).kind is not RoomKind.CORRIDOR:
            continue
        side_rooms = {
            other
            for door in building.doors
            if room_id in door.room_ids
            for other in door.room_ids
            if other != room_id
            and building.room(other).kind is not RoomKind.CORRIDOR
            and not building.room(other).is_exit
        }
        if len(side_rooms) >= 2 and side_rooms <= impassable:
            parts.append(
                f"{room_label(building, room_id)} i wszystkie pomieszczenia przy nim "
                f"({len(side_rooms)})"
            )
            covered |= side_rooms | {room_id}
    parts += [room_label(building, r) for r in room_ids if r not in covered]
    return ", ".join(parts)


def _duration(seconds: float) -> str:
    minutes, secs = divmod(round(seconds), 60)
    if not minutes:
        return f"{secs} s"
    return f"{minutes} min {secs} s" if secs else f"{minutes} min"
