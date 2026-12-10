"""Entities, value objects and cancellation rules of the reservation module (US-18, US-22)."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.shared.problems import DomainError


@dataclass(frozen=True, slots=True)
class Destination:
    id: UUID
    name: str
    city: str
    distance_km_from_base: int

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.city.strip():
            raise ValueError("destination name and city are required")
        distance = self.distance_km_from_base
        if isinstance(distance, bool) or not isinstance(distance, int) or distance <= 0:
            raise ValueError("distance from the main campus must be a positive integer")


KONYA_CAMPUS_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")
ESKISEHIR_CAMPUS_ID = UUID("9c2b0000-0000-4000-8000-00000000c043")
ISTANBUL_CAMPUS_ID = UUID("9c2b0000-0000-4000-8000-00000000c044")


def _catalog(*items: Destination) -> tuple[Destination, ...]:
    ids = [item.id for item in items]
    names = [item.name.casefold() for item in items]
    if len(ids) != len(set(ids)):
        raise ValueError("predefined destinations must have unique ids")
    if len(names) != len(set(names)):
        raise ValueError("predefined destinations must have unique names")
    return tuple(sorted(items, key=lambda item: item.name))


PREDEFINED_DESTINATIONS: tuple[Destination, ...] = _catalog(
    Destination(KONYA_CAMPUS_ID, "Konya Campus", "Konya", 200),
    Destination(ESKISEHIR_CAMPUS_ID, "Eskisehir Campus", "Eskisehir", 230),
    Destination(ISTANBUL_CAMPUS_ID, "Istanbul Campus", "Istanbul", 450),
)


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def periods_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    """Half-open intervals [start, end) overlap when each starts before the other ends."""
    start_a, end_a = as_utc(start_a), as_utc(end_a)
    start_b, end_b = as_utc(start_b), as_utc(end_b)
    return start_a < end_b and start_b < end_a


def assert_cancellable(status: str) -> None:
    if status == "CONFIRMED":
        return
    if status == "CANCELLED":
        detail = "The reservation is already cancelled."
    elif status == "COMPLETED":
        detail = "The trip has already been completed; the reservation cannot be cancelled."
    else:
        detail = f"The vehicle has already been picked up ({status}); the reservation cannot be cancelled."
    raise DomainError(409, "RESERVATION_NOT_CANCELLABLE", detail)
