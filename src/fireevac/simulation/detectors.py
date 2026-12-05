"""Wirtualne czujki SSP; nie jest to model certyfikowanej instalacji."""

from fireevac.contracts.models import Building, DetectorKind, DetectorState, RoomState

from .hazards import FireSettings, SmokeSettings


def update_detectors(
    building: Building,
    rooms: list[RoomState],
    previous: list[DetectorState],
    time_s: float,
    fire: FireSettings,
    smoke: SmokeSettings,
) -> list[DetectorState]:
    """Zachowuje czas pierwszego alarmu; ROP wymaga ręcznego uruchomienia.

    Obecny Scenario nie zawiera zgłoszeń ręcznych. Nie przypisujemy więc
    fikcyjnej aktywacji ROP samemu pojawieniu się dymu. Jeżeli stan poprzedni
    zawiera już zgłoszony alarm ROP, zachowujemy go tak jak pozostałe alarmy.
    """
    room_states = {r.room_id: r for r in rooms}
    old_states = {d.detector_id: d for d in previous}
    result = []
    for detector in building.detectors:
        old = old_states.get(detector.id)
        if old is not None and old.triggered:
            result.append(old)
            continue
        room = room_states[detector.room_id]
        triggered = (
            detector.kind == DetectorKind.SMOKE and room.smoke >= smoke.detector_threshold
        ) or (
            detector.kind == DetectorKind.HEAT
            and room.temperature_c is not None
            and room.temperature_c >= fire.heat_detector_threshold_c
        )
        result.append(DetectorState(
            detector_id=detector.id,
            triggered=triggered,
            triggered_at_s=time_s if triggered else None,
        ))
    return result
