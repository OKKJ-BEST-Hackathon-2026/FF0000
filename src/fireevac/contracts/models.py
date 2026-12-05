"""Wspólne modele danych - "formularze", którymi wymieniają się wszystkie moduły.

Zasady:
- modele są niemutowalne: kto dostał dane, nie zmieni ich innym
  (nowa wersja: `model_copy(update=...)`),
- nieznane pole to błąd: literówka w JSON zostanie wykryta od razu,
- nowe pola dodajemy tylko jako opcjonalne (z wartością domyślną); zmiana łamiąca stare dane
  wymaga podbicia SCHEMA_VERSION i uzgodnienia z zespołem,
- współrzędne to piksele planu piętra (początek w lewym górnym rogu, oś Y w dół);
  odległości w metrach liczymy przez `Floor.meters_per_pixel`,
- czas w sekundach od początku pożaru, temperatura w °C.

Ten plik zmienia tylko koordynator (osoba A) - patrz context.md.
"""

from datetime import UTC, datetime
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeFloat,
    NonNegativeInt,
    PositiveFloat,
    PositiveInt,
    model_validator,
)

SCHEMA_VERSION = 1

# Czytelne aliasy identyfikatorów (to zwykłe napisy, np. "414A", "KOR-2").
FloorId = str
RoomId = str
DoorId = str
DetectorId = str
PersonId = str

Fraction = Annotated[float, Field(ge=0.0, le=1.0)]
"""Liczba od 0 do 1 (np. natężenie ognia, gęstość dymu, pewność informacji)."""


def new_id() -> str:
    return uuid4().hex


def utc_now() -> datetime:
    return datetime.now(UTC)


class ContractModel(BaseModel):
    """Baza wszystkich modeli wymienianych między modułami."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------- słowniki wartości


class RoomKind(StrEnum):
    ROOM = "room"  # pokój mieszkalny
    CORRIDOR = "corridor"
    STAIRWELL = "stairwell"
    KITCHEN = "kitchen"
    BATHROOM = "bathroom"
    STORAGE = "storage"
    TECHNICAL = "technical"
    OTHER = "other"


class FuelLoad(StrEnum):
    """Ilość materiałów palnych w pomieszczeniu (wywiad 5.1, 5.3)."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class DoorKind(StrEnum):
    DOOR = "door"
    FIRE_DOOR = "fire_door"  # drzwi przeciwpożarowe
    OPENING = "opening"  # otwarte przejście, np. między odcinkami korytarza


class DetectorKind(StrEnum):
    """Urządzenia systemu sygnalizacji pożarowej (SSP)."""

    SMOKE = "smoke"
    HEAT = "heat"
    MANUAL_CALL_POINT = "manual_call_point"  # ręczny ostrzegacz pożarowy


class PersonStatus(StrEnum):
    UNAWARE = "unaware"  # jeszcze nie reaguje / czeka na potwierdzenie zagrożenia (wywiad 7.3)
    EVACUATING = "evacuating"
    EVACUATED = "evacuated"  # opuściła zagrożoną strefę
    TRAPPED = "trapped"  # nie ma bezpiecznej drogi wyjścia
    INCAPACITATED = "incapacitated"  # nieprzytomna / bez możliwości ruchu


class Mobility(StrEnum):
    NORMAL = "normal"
    REDUCED = "reduced"  # np. osoba z niepełnosprawnością (wywiad 7.2)


class InfoSource(StrEnum):
    """Skąd pochodzi informacja o osobie (wywiad 2.3, 6.2)."""

    SIMULATION = "simulation"  # prognoza symulacji
    SENSOR = "sensor"  # czujnik, np. przyszłe mmWave
    MANUAL = "manual"  # zgłoszenie człowieka


class SimulationStatus(StrEnum):
    RUNNING = "running"
    FINISHED = "finished"


class Priority(StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


# ---------------------------------------------------------------- budynek (dane stałe)


class Point(ContractModel):
    x: float
    y: float


class Floor(ContractModel):
    id: FloorId
    name: str
    level: int
    image: str | None = None  # ścieżka do obrazu planu względem katalogu projektu
    width_px: PositiveInt
    height_px: PositiveInt
    meters_per_pixel: PositiveFloat


class Room(ContractModel):
    id: RoomId
    name: str  # nazwa jak na planie, np. "Pokój 414A"
    floor_id: FloorId
    kind: RoomKind
    outline: list[Point] = Field(min_length=3)  # wierzchołki obrysu
    capacity: NonNegativeInt = 0  # liczba w nawiasie na planie
    fuel_load: FuelLoad = FuelLoad.MEDIUM
    hazardous_materials: list[str] = Field(default_factory=list)
    is_exit: bool = False  # dotarcie tutaj = opuszczenie zagrożonej strefy (np. klatka schodowa)


class Door(ContractModel):
    id: DoorId
    room_ids: tuple[RoomId, RoomId]
    position: Point
    kind: DoorKind = DoorKind.DOOR
    width_m: PositiveFloat = 0.9

    @model_validator(mode="after")
    def _different_rooms(self) -> "Door":
        if self.room_ids[0] == self.room_ids[1]:
            raise ValueError(f"Drzwi {self.id} łączą pomieszczenie samo ze sobą")
        return self


class Detector(ContractModel):
    id: DetectorId
    room_id: RoomId
    kind: DetectorKind = DetectorKind.SMOKE
    position: Point


class Building(ContractModel):
    schema_version: int = SCHEMA_VERSION
    id: str
    name: str
    floors: list[Floor] = Field(min_length=1)
    rooms: list[Room] = Field(min_length=1)
    doors: list[Door] = Field(default_factory=list)
    detectors: list[Detector] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_references(self) -> "Building":
        errors: list[str] = []
        for label, ids in (
            ("piętra", [f.id for f in self.floors]),
            ("pomieszczenia", [r.id for r in self.rooms]),
            ("drzwi", [d.id for d in self.doors]),
            ("czujki", [d.id for d in self.detectors]),
        ):
            duplicates = sorted({i for i in ids if ids.count(i) > 1})
            if duplicates:
                errors.append(f"Powtórzone identyfikatory ({label}): {', '.join(duplicates)}")

        floor_ids = {f.id for f in self.floors}
        room_ids = {r.id for r in self.rooms}
        for room in self.rooms:
            if room.floor_id not in floor_ids:
                errors.append(
                    f"Pomieszczenie {room.id} wskazuje nieistniejące piętro {room.floor_id}"
                )
        for door in self.doors:
            for room_id in door.room_ids:
                if room_id not in room_ids:
                    errors.append(
                        f"Drzwi {door.id} prowadzą do nieistniejącego pomieszczenia {room_id}"
                    )
        for detector in self.detectors:
            if detector.room_id not in room_ids:
                errors.append(
                    f"Czujka {detector.id} jest w nieistniejącym pomieszczeniu {detector.room_id}"
                )
        if not any(r.is_exit for r in self.rooms):
            errors.append("Budynek nie ma żadnego wyjścia (pomieszczenia z is_exit = true)")

        if errors:
            raise ValueError("\n".join(errors))
        return self

    @cached_property
    def _rooms_by_id(self) -> dict[RoomId, Room]:
        return {r.id: r for r in self.rooms}

    @cached_property
    def _doors_by_id(self) -> dict[DoorId, Door]:
        return {d.id: d for d in self.doors}

    def room(self, room_id: RoomId) -> Room:
        return self._rooms_by_id[room_id]

    def door(self, door_id: DoorId) -> Door:
        return self._doors_by_id[door_id]

    def doors_between(self, room_a: RoomId, room_b: RoomId) -> list[Door]:
        return [d for d in self.doors if set(d.room_ids) == {room_a, room_b}]


# ---------------------------------------------------------------- scenariusz (wejście symulacji)


class PeopleGroup(ContractModel):
    room_id: RoomId
    count: PositiveInt
    mobility: Mobility = Mobility.NORMAL


class Scenario(ContractModel):
    name: str
    fire_origin_room_ids: list[RoomId] = Field(min_length=1)
    people: list[PeopleGroup] = Field(default_factory=list)  # puste = pokoje pełne wg pojemności
    blocked_door_ids: list[DoorId] = Field(default_factory=list)
    drills_done: bool = False  # czy były ćwiczenia ewakuacyjne (wywiad 7.1)
    duration_s: PositiveFloat = 600.0

    def validate_against(self, building: Building) -> None:
        """Sprawdza, czy scenariusz odwołuje się tylko do istniejących elementów budynku."""
        room_ids = {r.id for r in building.rooms}
        door_ids = {d.id for d in building.doors}
        errors = [
            f"Ognisko w nieistniejącym pomieszczeniu {r}"
            for r in self.fire_origin_room_ids
            if r not in room_ids
        ]
        errors += [
            f"Ludzie w nieistniejącym pomieszczeniu {g.room_id}"
            for g in self.people
            if g.room_id not in room_ids
        ]
        errors += [f"Nieistniejące drzwi {d}" for d in self.blocked_door_ids if d not in door_ids]
        if errors:
            raise ValueError("\n".join(errors))


# ---------------------------------------------------------------- stan symulacji (co tick)


class RoomState(ContractModel):
    room_id: RoomId
    fire: Fraction = 0.0  # natężenie ognia
    smoke: Fraction = 0.0  # gęstość dymu
    temperature_c: float | None = None
    passable: bool = True  # czy da się bezpiecznie przejść


class DoorState(ContractModel):
    door_id: DoorId
    is_open: bool = True
    is_blocked: bool = False  # np. zastawione wyjście ewakuacyjne


class DetectorState(ContractModel):
    detector_id: DetectorId
    triggered: bool = False
    triggered_at_s: NonNegativeFloat | None = None  # kolejność zadziałania = kierunek dymu


class Person(ContractModel):
    id: PersonId
    room_id: RoomId | None  # None tylko po ewakuacji
    position: Point | None = None
    status: PersonStatus
    mobility: Mobility = Mobility.NORMAL
    source: InfoSource = InfoSource.SIMULATION
    confidence: Fraction = 1.0  # pewność informacji o tej osobie

    @model_validator(mode="after")
    def _room_matches_status(self) -> "Person":
        evacuated = self.status is PersonStatus.EVACUATED
        if evacuated and self.room_id is not None:
            raise ValueError(f"Osoba {self.id} jest ewakuowana, więc nie może mieć pomieszczenia")
        if not evacuated and self.room_id is None:
            raise ValueError(f"Osoba {self.id} nie jest ewakuowana, więc musi mieć pomieszczenie")
        return self


class Route(ContractModel):
    """Zalecana droga ewakuacji z danego pomieszczenia."""

    from_room_id: RoomId
    path: list[RoomId] = Field(min_length=1)  # kolejne pomieszczenia, od startu do wyjścia
    exit_room_id: RoomId
    length_m: NonNegativeFloat
    safe: bool  # False = trasa prowadzi przez zagrożenie

    @model_validator(mode="after")
    def _path_ends(self) -> "Route":
        if self.path[0] != self.from_room_id or self.path[-1] != self.exit_room_id:
            raise ValueError(
                f"Trasa z {self.from_room_id} musi zaczynać się w tym pomieszczeniu "
                f"i kończyć w wyjściu {self.exit_room_id}"
            )
        return self


class SimulationSnapshot(ContractModel):
    """Pełny stan symulacji w jednej chwili. Budynek wysyłany jest osobno (building.loaded)."""

    schema_version: int = SCHEMA_VERSION
    building_id: str
    tick: NonNegativeInt
    time_s: NonNegativeFloat
    status: SimulationStatus = SimulationStatus.RUNNING
    rooms: list[RoomState] = Field(default_factory=list)
    doors: list[DoorState] = Field(default_factory=list)
    detectors: list[DetectorState] = Field(default_factory=list)
    people: list[Person] = Field(default_factory=list)
    routes: list[Route] = Field(default_factory=list)

    def validate_against(self, building: Building) -> None:
        """Sprawdza, czy snapshot pasuje do budynku (identyfikatory, wyjścia, ciągłość tras)."""
        errors: list[str] = []
        if self.building_id != building.id:
            errors.append(f"Snapshot dotyczy budynku {self.building_id}, a nie {building.id}")
        room_ids = {r.id for r in building.rooms}
        door_ids = {d.id for d in building.doors}
        detector_ids = {d.id for d in building.detectors}
        exit_ids = {r.id for r in building.rooms if r.is_exit}

        errors += [
            f"Nieznane pomieszczenie {s.room_id}" for s in self.rooms if s.room_id not in room_ids
        ]
        errors += [f"Nieznane drzwi {s.door_id}" for s in self.doors if s.door_id not in door_ids]
        errors += [
            f"Nieznana czujka {s.detector_id}"
            for s in self.detectors
            if s.detector_id not in detector_ids
        ]
        errors += [
            f"Osoba {p.id} w nieznanym pomieszczeniu {p.room_id}"
            for p in self.people
            if p.room_id is not None and p.room_id not in room_ids
        ]
        person_ids = [p.id for p in self.people]
        errors += [
            f"Powtórzona osoba {i}"
            for i in sorted({i for i in person_ids if person_ids.count(i) > 1})
        ]

        for route in self.routes:
            unknown = [r for r in route.path if r not in room_ids]
            if unknown:
                errors.append(
                    f"Trasa z {route.from_room_id} zawiera nieznane pomieszczenia {unknown}"
                )
                continue
            if route.exit_room_id not in exit_ids:
                errors.append(f"Trasa z {route.from_room_id} nie kończy się w wyjściu")
            for a, b in zip(route.path, route.path[1:], strict=False):
                if not building.doors_between(a, b):
                    errors.append(f"Trasa z {route.from_room_id}: brak przejścia między {a} i {b}")
        if errors:
            raise ValueError("\n".join(errors))


# ---------------------------------------------------------------- meldunki i czat


class RoomCount(ContractModel):
    room_id: RoomId
    count: PositiveInt


class HazardousMaterial(ContractModel):
    room_id: RoomId
    description: str


class SituationReport(ContractModel):
    """Fakty dla dowódcy liczone kodem (nie przez LLM), w kolejności z wywiadu (1.1, 1.2).

    None = nie wiadomo (wersja podstawowa nie liczy ludzi ani rot) - to nie to samo co 0.
    """

    people_in_building: NonNegativeInt | None = None
    people_trapped: list[RoomCount] = Field(default_factory=list)
    hazardous_materials: list[HazardousMaterial] = Field(default_factory=list)
    seconds_since_first_alarm: NonNegativeFloat | None = None  # None = żaden alarm SSP
    # Pomieszczenia czujek dymu/ciepła w kolejności zadziałania (= kierunek dymu);
    # pierwsze = pierwszy alarm. Ręczne ostrzegacze pominięte - wskazują człowieka, nie dym.
    alarm_order_room_ids: list[RoomId] = Field(default_factory=list)
    rooms_on_fire: list[RoomId] = Field(default_factory=list)
    fire_seats: NonNegativeInt = 0  # liczba niezależnych ognisk
    blocked_exits: list[RoomId] = Field(default_factory=list)  # zastawione lub zadymione
    open_exits: list[RoomId] = Field(default_factory=list)  # drożne i da się do nich dojść
    # Wyjście samo drożne, ale każde dojście do niego (sąsiednie pomieszczenie) nieprzejezdne.
    cut_off_exits: list[RoomId] = Field(default_factory=list)
    impassable_rooms: list[RoomId] = Field(default_factory=list)
    recommended_teams: NonNegativeInt | None = None  # szacowana liczba rot do rozpoznania


class Advisory(ContractModel):
    """Meldunek / rekomendacja dla dowódcy."""

    id: str = Field(default_factory=new_id)
    created_at: datetime = Field(default_factory=utc_now)
    based_on_tick: NonNegativeInt
    priority: Priority
    title: str
    text: str  # krótki tekst do odczytania na głos
    room_ids: list[RoomId] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    situation: SituationReport


class ChatRequest(ContractModel):
    id: str = Field(default_factory=new_id)
    created_at: datetime = Field(default_factory=utc_now)
    text: str = Field(min_length=1)


class ChatResponse(ContractModel):
    id: str = Field(default_factory=new_id)
    created_at: datetime = Field(default_factory=utc_now)
    request_id: str
    text: str
    based_on_tick: NonNegativeInt | None = None


# ---------------------------------------------------------------- odczyt i zapis plików


def read_json[M: BaseModel](path: str | Path, model: type[M]) -> M:
    """Wczytuje plik JSON i sprawdza go względem modelu (błąd = czytelny opis problemu)."""
    return model.model_validate_json(Path(path).read_text(encoding="utf-8"))


def write_json(path: str | Path, obj: BaseModel) -> None:
    Path(path).write_text(obj.model_dump_json(indent=2) + "\n", encoding="utf-8")
