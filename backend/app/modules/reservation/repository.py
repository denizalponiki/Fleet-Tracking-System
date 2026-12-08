"""Predefined destinations and confirmed trip windows of the reservation module.

Release 1 destinations are a fixed list (system_vision.md assumption A2), not created
through the API. The same ids are what US-47 loads into the location table.
US-20 replaces the in-memory window list with the reservation table. The overlap rule is the
same half-open range: a trip that starts when another ends is allowed.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination, periods_overlap

_BLOCKING_STATUSES = frozenset({"CONFIRMED", "ACTIVE"})


@dataclass(frozen=True, slots=True)
class ReservationWindow:
    vehicle_id: UUID
    start_at: datetime
    end_at: datetime
    status: str = "CONFIRMED"


_windows: list[ReservationWindow] = []


def list_destinations() -> list[Destination]:
    return list(PREDEFINED_DESTINATIONS)


def clear() -> None:
    _windows.clear()


def add_window(window: ReservationWindow) -> None:
    _windows.append(window)


def has_overlap(vehicle_id: UUID, start_at: datetime, end_at: datetime) -> bool:
    return any(
        window.vehicle_id == vehicle_id
        and window.status in _BLOCKING_STATUSES
        and periods_overlap(window.start_at, window.end_at, start_at, end_at)
        for window in _windows
    )
