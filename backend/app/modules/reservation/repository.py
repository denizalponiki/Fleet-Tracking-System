"""Confirmed trip windows used by recommendation conflict checks.

US-20 replaces this in-memory list with the reservation table. The overlap rule is the
same half-open range: a trip that starts when another ends is allowed.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.modules.reservation.domain import periods_overlap

_BLOCKING_STATUSES = frozenset({"CONFIRMED", "ACTIVE"})


@dataclass(frozen=True, slots=True)
class ReservationWindow:
    vehicle_id: UUID
    start_at: datetime
    end_at: datetime
    status: str = "CONFIRMED"


_windows: list[ReservationWindow] = []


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
