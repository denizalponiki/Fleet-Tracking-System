"""Entities, value objects and business rules of the reservation module.

Trip destinations are a predefined list (system_vision.md assumption A2). Each one carries
the one-way road distance from the main campus, which is what US-18 returns.
Overlap uses a half-open range so back-to-back trips are allowed (ADR-004).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.shared.problems import DomainError

MAX_TRIP = timedelta(days=14)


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


# Stable ids. Konya matches the Location example in docs/openapi.yaml (200 km one way).
# The other campuses are the rest of the predefined list a staff member chooses from.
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
    """Half-open ranges [start, end). A trip that starts when another ends does not overlap."""
    start_a, end_a, start_b, end_b = as_utc(start_a), as_utc(end_a), as_utc(start_b), as_utc(end_b)
    return start_a < end_b and start_b < end_a


def validate_reservation_window(start_at: datetime, end_at: datetime) -> None:
    start_at, end_at = as_utc(start_at), as_utc(end_at)
    errors: list[dict[str, str]] = []
    if end_at <= start_at:
        errors.append({"field": "endAt", "message": "endAt must be after startAt."})
    elif end_at > start_at + MAX_TRIP:
        errors.append({"field": "endAt", "message": "endAt must be at most 14 days after startAt."})
    if errors:
        detail = f"{len(errors)} field{'s are' if len(errors) != 1 else ' is'} invalid."
        raise DomainError(400, "VALIDATION_ERROR", detail, errors=errors)
