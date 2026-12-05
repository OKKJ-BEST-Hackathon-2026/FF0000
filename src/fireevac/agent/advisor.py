"""Agent dla dowódcy: meldunek z faktów (situation.py) ułożony szablonem jak przez radio.

Tekst układa wymienna funkcja `writer` (domyślnie szablon `render_report`). Gdy zespół
zdecyduje się na LLM, wystarczy podać inny `writer` (llm.py, prompts.py), a szablon
zostanie zapasem działającym bez internetu.

Zasada krótkich list (żeby meldunek dało się przeczytać przez radio):
korytarze i klatki zawsze z nazwy (to drogi ucieczki), pokoje i inne pomieszczenia
z nazwy najwyżej `MAX_NAMED`, przedpokoje tylko jako liczba.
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

MAX_NAMED = 4  # ile pokoi (i ile innych pomieszczeń) wymienić z nazwy w jednej linii

# Rodzaje opisywane słowem + numerem; pozostałe - nazwą z planu („kuchnia przy klatce K2”).
KIND_WORDS = {
    RoomKind.CORRIDOR: ("korytarz", "korytarze"),
    RoomKind.STAIRWELL: ("klatka", "klatki"),
    RoomKind.ROOM: ("pokój", "pokoje"),
}
ESCAPE_KINDS = {RoomKind.CORRIDOR, RoomKind.STAIRWELL}
VESTIBULE = "przedpokój"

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
                dict.fromkeys(
                    report.rooms_on_fire
                    + report.impassable_rooms
                    + report.blocked_exits
                    + report.cut_off_exits
                )
            ),
            situation=report,
        )

    async def answer(
        self, building: Building, snapshot: SimulationSnapshot | None, request: ChatRequest
    ) -> ChatResponse:
        raise NotImplementedError("Pytania dowódcy (czat) są wstrzymane do decyzji zespołu")


def report_priority(building: Building, report: SituationReport) -> Priority:
    """Krytyczne: zablokowane lub odcięte wyjście, brak dostępnego wyjścia albo nieprzejezdna
    droga ewakuacyjna. Ostrzeżenie: ogień lub nieprzejezdne pomieszczenie. Inaczej: informacja."""
    if (
        report.blocked_exits
        or report.cut_off_exits
        or not report.open_exits
        or any(building.room(r).kind in ESCAPE_KINDS for r in report.impassable_rooms)
    ):
        return Priority.CRITICAL
    if report.rooms_on_fire or report.impassable_rooms:
        return Priority.WARNING
    return Priority.INFO


def report_title(building: Building, report: SituationReport) -> str:
    if report.rooms_on_fire:
        return "Pożar: " + grouped(building, report.rooms_on_fire)
    if report.impassable_rooms:
        return "Zadymienie: " + grouped(building, report.impassable_rooms)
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
        header += f" {format_duration(report.seconds_since_first_alarm)} od pierwszego alarmu."
    lines = [header]

    if report.rooms_on_fire:
        lines.append(
            f"Ogień: {grouped(building, report.rooms_on_fire)}. Ognisk: {report.fire_seats}."
        )
    if report.alarm_order_room_ids:
        lines.append(_alarm_line(building, report.alarm_order_room_ids))
    if report.impassable_rooms:
        lines.append(f"Nieprzejezdne: {grouped(building, report.impassable_rooms)}.")
    lines += _exit_lines(building, report)
    lines.append("Brak danych o ludziach.")
    return "\n".join(lines)


def _alarm_line(building: Building, order: list[RoomId]) -> str:
    """Pierwsza czujka, droga dymu po korytarzach i klatkach (w kolejności) i liczba alarmów.

    Kuchnie, pokoje itp. nie wchodzą do drogi dymu - liczą się tylko w liczbie alarmów."""
    line = f"Pierwsza czujka: {room_label(building, order[0])}."
    path = [r for r in order if building.room(r).kind in ESCAPE_KINDS]
    if path:
        line += " Dym idzie: " + ", ".join(room_label(building, r) for r in path) + "."
    if len(order) > 1:
        line += f" Alarm w {len(order)} pomieszczeniach."
    return line


def _exit_lines(building: Building, report: SituationReport) -> list[str]:
    lines = []
    if report.blocked_exits:
        word = "Zablokowane wyjście" if len(report.blocked_exits) == 1 else "Zablokowane wyjścia"
        lines.append(f"{word}: {grouped(building, report.blocked_exits)}.")
    impassable = set(report.impassable_rooms)
    for exit_id in report.cut_off_exits:
        approaches = [r for r in _neighbours(building, exit_id) if r in impassable]
        label = room_label(building, exit_id)
        lines.append(
            f"{label[0].upper()}{label[1:]} odcięta – dojście "
            f"({grouped(building, approaches)}) nieprzejezdne."
        )
    others_closed = report.blocked_exits or report.cut_off_exits
    if not report.open_exits:
        lines.append("Brak dostępnych wyjść!")
    elif len(report.open_exits) == 1 and others_closed:
        lines.append(f"Jedyne drożne wyjście: {grouped(building, report.open_exits)}.")
    elif others_closed:
        lines.append(f"Drożne wyjścia: {grouped(building, report.open_exits)}.")
    else:
        lines.append("Wszystkie wyjścia drożne.")
    return lines


def room_label(building: Building, room_id: RoomId) -> str:
    """Nazwa pod radio: „pokój 414A”, „korytarz KOR-2”, „klatka K2”, a pozostałe pomieszczenia
    nazwą z planu: „przedpokój 414A/414B”, „kuchnia przy klatce K2”, „magazyn 405A”."""
    room = building.room(room_id)
    if room.kind in KIND_WORDS:
        return f"{KIND_WORDS[room.kind][0]} {room_id}"
    return room.name[:1].lower() + room.name[1:]


def grouped(building: Building, room_ids: list[RoomId]) -> str:
    """Lista pomieszczeń pogrupowana według rodzaju, w kolejności: korytarze, klatki, pokoje,
    inne pomieszczenia, przedpokoje (od dwóch - tylko liczba).
    Np. „korytarze KOR-2, KOR-3; pokoje 414A, 414B; 4 przedpokoje”."""
    by_kind: dict[RoomKind, list[RoomId]] = {kind: [] for kind in KIND_WORDS}
    others: list[str] = []
    vestibules: list[str] = []
    for room_id in room_ids:
        kind = building.room(room_id).kind
        label = room_label(building, room_id)
        if kind in by_kind:
            by_kind[kind].append(room_id)
        elif label.startswith(VESTIBULE):
            vestibules.append(label)
        else:
            others.append(label)

    parts = []
    for kind, ids in by_kind.items():
        if ids:
            singular, plural = KIND_WORDS[kind]
            limit = None if kind in ESCAPE_KINDS else MAX_NAMED
            parts.append(f"{singular if len(ids) == 1 else plural} {_names(ids, limit)}")
    if others:
        parts.append(_names(others, MAX_NAMED))
    if len(vestibules) == 1:
        parts.append(vestibules[0])
    elif vestibules:
        parts.append(f"{len(vestibules)} {_vestibules_word(len(vestibules))}")
    return "; ".join(parts)


def _names(names: list[str], limit: int | None) -> str:
    if limit is None or len(names) <= limit:
        return ", ".join(names)
    return ", ".join(names[:limit]) + f" i jeszcze {len(names) - limit}"


def _vestibules_word(count: int) -> str:
    """Odmiana po liczebniku: 2 przedpokoje, 5 przedpokojów, 22 przedpokoje, 12 przedpokojów."""
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "przedpokoje"
    return "przedpokojów"


def _neighbours(building: Building, room_id: RoomId) -> list[RoomId]:
    return [
        other
        for door in building.doors
        if room_id in door.room_ids
        for other in door.room_ids
        if other != room_id
    ]


def format_duration(seconds: float) -> str:
    minutes, secs = divmod(round(seconds), 60)
    if not minutes:
        return f"{secs} s"
    return f"{minutes} min {secs} s" if secs else f"{minutes} min"
