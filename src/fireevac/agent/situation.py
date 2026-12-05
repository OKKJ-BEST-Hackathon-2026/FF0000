"""Meldunek z faktów: liczony kodem, nie przez LLM (context.md, sekcje 8 i 12).

Wersja podstawowa opisuje tylko pożar: czas od pierwszego alarmu, kolejność alarmów (kierunek
dymu), co się pali, ile jest ognisk, co jest nieprzejezdne, które wyjścia są zablokowane,
które odcięte (nie da się do nich dojść), a które drożne. Ludzi, rot i substancji
niebezpiecznych nie podaje - pola zostają puste (None = nie wiadomo, a nie 0).
"""

from fireevac.contracts.models import (
    Building,
    DetectorKind,
    DoorState,
    RoomId,
    RoomState,
    SimulationSnapshot,
    SituationReport,
)


def build_situation_report(building: Building, snapshot: SimulationSnapshot) -> SituationReport:
    rooms = {s.room_id: s for s in snapshot.rooms}
    doors = {s.door_id: s for s in snapshot.doors}

    def room_state(room_id: RoomId) -> RoomState:
        return rooms.get(room_id) or RoomState(room_id=room_id)

    def door_state(door_id: str) -> DoorState:
        return doors.get(door_id) or DoorState(door_id=door_id)

    def exit_blocked(room_id: RoomId) -> bool:
        exit_doors = [door_state(d.id) for d in building.doors if room_id in d.room_ids]
        all_doors_blocked = bool(exit_doors) and all(s.is_blocked for s in exit_doors)
        return all_doors_blocked or not room_state(room_id).passable

    def exit_cut_off(room_id: RoomId) -> bool:
        """Do wyjścia nie da się dojść: każde sąsiednie pomieszczenie za niezastawionymi
        drzwiami jest nieprzejezdne."""
        approaches = [
            other
            for d in building.doors
            if room_id in d.room_ids and not door_state(d.id).is_blocked
            for other in d.room_ids
            if other != room_id
        ]
        return not any(room_state(r).passable for r in approaches)

    on_fire = [r.id for r in building.rooms if room_state(r.id).fire > 0]
    exits = [r.id for r in building.rooms if r.is_exit]
    blocked = [r for r in exits if exit_blocked(r)]
    cut_off = [r for r in exits if r not in blocked and exit_cut_off(r)]
    alarm_times = [
        s.triggered_at_s for s in snapshot.detectors if s.triggered and s.triggered_at_s is not None
    ]

    return SituationReport(
        seconds_since_first_alarm=(
            max(snapshot.time_s - min(alarm_times), 0.0) if alarm_times else None
        ),
        alarm_order_room_ids=_alarm_order(building, snapshot),
        rooms_on_fire=on_fire,
        fire_seats=_count_fire_seats(building, on_fire),
        blocked_exits=blocked,
        open_exits=[r for r in exits if r not in blocked and r not in cut_off],
        cut_off_exits=cut_off,
        impassable_rooms=[r.id for r in building.rooms if not room_state(r.id).passable],
    )


def _alarm_order(building: Building, snapshot: SimulationSnapshot) -> list[RoomId]:
    """Pomieszczenia czujek dymu/ciepła w kolejności zadziałania (bez powtórzeń)."""
    detectors = {d.id: d for d in building.detectors}
    room_index = {r.id: i for i, r in enumerate(building.rooms)}
    triggered = [
        (s.triggered_at_s, detectors[s.detector_id].room_id)
        for s in snapshot.detectors
        if s.triggered
        and s.triggered_at_s is not None
        and s.detector_id in detectors
        and detectors[s.detector_id].kind is not DetectorKind.MANUAL_CALL_POINT
    ]
    order: list[RoomId] = []
    for _, room_id in sorted(triggered, key=lambda t: (t[0], room_index.get(t[1], 0))):
        if room_id not in order:
            order.append(room_id)
    return order


def _count_fire_seats(building: Building, on_fire: list[RoomId]) -> int:
    """Płonące pomieszczenia połączone przejściami tworzą jedno ognisko."""
    remaining = set(on_fire)
    seats = 0
    while remaining:
        seats += 1
        stack = [remaining.pop()]
        while stack:
            current = stack.pop()
            for door in building.doors:
                if current in door.room_ids:
                    for neighbour in door.room_ids:
                        if neighbour in remaining:
                            remaining.remove(neighbour)
                            stack.append(neighbour)
    return seats
