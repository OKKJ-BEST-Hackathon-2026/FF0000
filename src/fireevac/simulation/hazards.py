"""Uproszczony model zagrożenia na grafie pomieszczeń (wyłącznie demo).

Ogień i dym to umowne wartości 0–1, nie wielkości fizyczne. Parametry
skalibrowano do przykładowej stopklatki i wywiadu, a nie do pomiarów pożaru.
Nie należy używać tego modelu do podejmowania decyzji w realnym zagrożeniu.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from fireevac.contracts.models import (
    Building,
    DoorKind,
    DoorState,
    Fraction,
    FuelLoad,
    RoomState,
    Scenario,
)

Positive = Annotated[float, Field(gt=0)]
NonNegative = Annotated[float, Field(ge=0)]
PositiveFraction = Annotated[float, Field(gt=0, le=1)]


class FireSettings(BaseModel):
    """Parametry umownego wzrostu ognia i temperatury."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    initial_intensity: PositiveFraction = 0.04
    growth_per_s: Positive = 0.004
    fuel_low: Positive = 0.55
    fuel_medium: Positive = 1.0
    fuel_high: Positive = 1.6
    spread_threshold: PositiveFraction = 0.85
    impassable_threshold: PositiveFraction = 0.15
    ambient_temperature_c: float = 20.0
    temperature_rise_c: Positive = 450.0
    impassable_temperature_c: float = 65.0
    heat_detector_threshold_c: float = 57.0


class SmokeSettings(BaseModel):
    """Parametry umownej gęstości dymu i jego przenikania."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    production_per_s: NonNegative = 0.055
    spread_per_s: NonNegative = 0.024
    opening_factor: Positive = 0.5
    closed_door_factor: Fraction = 0.2
    closed_fire_door_factor: Fraction = 0.02
    dissipation_per_s: NonNegative = 0.001
    temperature_rise_c: NonNegative = 70.0
    impassable_threshold: PositiveFraction = 0.6
    detector_threshold: PositiveFraction = 0.15


def _room_state(
    room_id: str, fire: float, smoke: float, fire_settings: FireSettings,
    smoke_settings: SmokeSettings,
) -> RoomState:
    temperature = (
        fire_settings.ambient_temperature_c
        + fire_settings.temperature_rise_c * fire
        + smoke_settings.temperature_rise_c * smoke
    )
    return RoomState(
        room_id=room_id,
        fire=fire,
        smoke=smoke,
        temperature_c=temperature,
        passable=(
            fire < fire_settings.impassable_threshold
            and smoke < smoke_settings.impassable_threshold
            and temperature < fire_settings.impassable_temperature_c
        ),
    )


def initial_hazards(
    building: Building, scenario: Scenario, fire: FireSettings, smoke: SmokeSettings,
) -> tuple[list[RoomState], list[DoorState]]:
    """Stan t=0: ogniska ze scenariusza i komplet stanów drzwi.

    Założenie demo (brak pola początkowego otwarcia w kontrakcie): otwarte
    przejścia i zwykłe drzwi przy ognisku; pozostałe drzwi zamknięte, lecz
    niezablokowane można otworzyć podczas ewakuacji. Zastawienie nie oznacza
    szczelności na dym; otwarte przejście pozostaje otwarte także zastawione.
    """
    origins = set(scenario.fire_origin_room_ids)
    blocked = set(scenario.blocked_door_ids)
    rooms = [
        _room_state(r.id, fire.initial_intensity if r.id in origins else 0.0, 0.0, fire, smoke)
        for r in building.rooms
    ]
    doors = [
        DoorState(
            door_id=d.id,
            is_open=(
                d.kind == DoorKind.OPENING
                or (d.kind == DoorKind.DOOR and d.id not in blocked
                    and bool(origins.intersection(d.room_ids)))
            ),
            is_blocked=d.id in blocked,
        )
        for d in building.doors
    ]
    return rooms, doors


def advance_hazards(
    building: Building,
    rooms: list[RoomState],
    doors: list[DoorState],
    dt_s: float,
    fire: FireSettings,
    smoke: SmokeSettings,
) -> list[RoomState]:
    """Jeden krok modelu (maks. 1 s w Engine), ze wspólnego starego stanu.

    Ogień zapala tylko bezpośredniego sąsiada przez otwarte przejście, po
    osiągnięciu progu. Dym przenika także przez zamknięte drzwi (słabiej przez
    przeciwpożarowe). Dym jest wskaźnikiem, nie masą: napływ określa największy
    lokalny gradient, dzięki czemu liczba drzwi nie zwiększa sztucznie tempa.
    W otwartym korytarzu dym przemieszcza się swobodniej niż przez zamknięte
    drzwi. Współczynnik opening_factor uwzględnia umowną długość odcinka.
    """
    previous = {r.room_id: r for r in rooms}
    door_states = {d.door_id: d for d in doors}
    ignition: set[str] = set()
    inflow = dict.fromkeys(previous, 0.0)

    for door in building.doors:
        a, b = door.room_ids
        state = door_states[door.id]
        if state.is_open:
            if previous[a].fire >= fire.spread_threshold:
                ignition.add(b)
            if previous[b].fire >= fire.spread_threshold:
                ignition.add(a)
            factor = smoke.opening_factor if door.kind == DoorKind.OPENING else 1.0
        else:
            factor = (
                smoke.closed_fire_door_factor
                if door.kind == DoorKind.FIRE_DOOR else smoke.closed_door_factor
            )
        gradient = (previous[a].smoke - previous[b].smoke) * factor
        inflow[b] = max(inflow[b], gradient)
        inflow[a] = max(inflow[a], -gradient)

    fuel_factors = {
        FuelLoad.LOW: fire.fuel_low,
        FuelLoad.MEDIUM: fire.fuel_medium,
        FuelLoad.HIGH: fire.fuel_high,
    }
    result = []
    for room in building.rooms:
        old = previous[room.id]
        intensity = old.fire
        if intensity > 0:
            growth = fire.growth_per_s * fuel_factors[room.fuel_load] * dt_s
            intensity = min(1.0, intensity + growth)
        elif room.id in ignition:
            intensity = fire.initial_intensity

        production = smoke.production_per_s * old.fire * (1.0 - old.smoke)
        spread = smoke.spread_per_s * inflow[room.id]
        loss = smoke.dissipation_per_s * old.smoke
        density = max(0.0, min(1.0, old.smoke + dt_s * (production + spread - loss)))
        result.append(_room_state(room.id, intensity, density, fire, smoke))
    return result
