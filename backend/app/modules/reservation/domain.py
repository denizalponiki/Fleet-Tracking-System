"""Entities, value objects and business rules of the reservation module.

Trip destinations are a predefined list (system_vision.md assumption A2). Each one carries
the one-way road distance from the main campus, which is what US-18 returns.
Recommendation checks run in the order fixed by docs/openapi.yaml `getVehicleRecommendations`:
seat capacity, driver licence, calendar conflict, maintenance, then scoring.
Overlap uses a half-open range so back-to-back trips are allowed (ADR-004).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.shared.problems import DomainError

MAINTENANCE_BLOCK_CODES = frozenset({"MAINTENANCE_DUE", "MAINTENANCE_DUE_SOON"})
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


@dataclass(frozen=True, slots=True)
class Reason:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class VehicleCandidate:
    id: UUID
    plate: str
    type: str
    seat_count: int
    odometer_km: int
    status: str
    required_license_class: str


@dataclass(frozen=True, slots=True)
class ClassifiedVehicle:
    vehicle: VehicleCandidate
    blocked: bool
    reasons: tuple[Reason, ...]
    warnings: tuple[Reason, ...]
    score: float


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def validate_trip_window(start_at: datetime, end_at: datetime) -> None:
    if as_utc(end_at) <= as_utc(start_at):
        raise DomainError(
            400,
            "VALIDATION_ERROR",
            "1 field is invalid.",
            errors=[{"field": "endAt", "message": "endAt must be after startAt."}],
        )


def periods_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    """Half-open ranges [start, end). A trip that starts when another ends does not overlap."""
    start_a, end_a, start_b, end_b = as_utc(start_a), as_utc(end_a), as_utc(start_b), as_utc(end_b)
    return start_a < end_b and start_b < end_a


def validate_reservation_window(
    start_at: datetime, end_at: datetime, *, now: datetime | None = None
) -> None:
    start_at, end_at = as_utc(start_at), as_utc(end_at)
    current = as_utc(now) if now is not None else datetime.now(UTC)
    errors: list[dict[str, str]] = []
    if start_at < current:
        errors.append({"field": "startAt", "message": "startAt must not be in the past."})
    if end_at <= start_at:
        errors.append({"field": "endAt", "message": "endAt must be after startAt."})
    elif end_at > start_at + MAX_TRIP:
        errors.append({"field": "endAt", "message": "endAt must be at most 14 days after startAt."})
    if errors:
        detail = f"{len(errors)} field{'s are' if len(errors) != 1 else ' is'} invalid."
        raise DomainError(400, "VALIDATION_ERROR", detail, errors=errors)


def classify_vehicle(
    vehicle: VehicleCandidate,
    *,
    seats: int,
    overlaps: bool,
    eligible: bool,
    eligibility_reasons: tuple[Reason, ...],
    maintenance_blocks: tuple[Reason, ...],
    maintenance_warnings: tuple[Reason, ...],
) -> ClassifiedVehicle:
    reasons: list[Reason] = []
    if vehicle.seat_count < seats:
        reasons.append(
            Reason(
                "INSUFFICIENT_SEATS",
                f"The vehicle has {vehicle.seat_count} seats; {seats} are needed.",
            )
        )
    if not eligible:
        reasons.extend(
            eligibility_reasons
            or (
                Reason(
                    "LICENSE_CLASS_MISMATCH",
                    "The driver is not eligible for this vehicle.",
                ),
            )
        )
    if overlaps:
        reasons.append(Reason("CALENDAR_CONFLICT", f"{vehicle.plate} is already reserved in this period."))
    if vehicle.status != "AVAILABLE":
        reasons.append(Reason("VEHICLE_NOT_AVAILABLE", f"{vehicle.plate} is {vehicle.status}."))
    reasons.extend(reason for reason in maintenance_blocks if reason.code in MAINTENANCE_BLOCK_CODES)
    if reasons:
        return ClassifiedVehicle(vehicle, True, tuple(reasons), (), 0.0)
    warnings = tuple(reason for reason in maintenance_warnings if reason.code == "MAINTENANCE_DUE_SOON")
    score = 0.72 if warnings else 1.0
    return ClassifiedVehicle(vehicle, False, (), warnings, score)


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


_VALID_FOR_FUEL = frozenset({"CONFIRMED", "ACTIVE", "COMPLETED"})
PICKUP_WINDOW = timedelta(hours=2)


def reservation_covers_timestamp(status: str, start_at: datetime, end_at: datetime, at: datetime) -> bool:
    """True when a non-cancelled reservation covers ``at`` (US-31 OUTSIDE_RESERVATION check).

    Includes the 2-hour early pickup window before ``start_at`` (#375). Boundaries are inclusive
    (``start_at - 2h <= at <= end_at``). An ``ACTIVE`` reservation whose ``end_at`` has passed
    (late return) covers any ``at >= start_at - 2h``.
    """
    if status not in _VALID_FOR_FUEL:
        return False
    at_utc = as_utc(at)
    effective_start = as_utc(start_at) - PICKUP_WINDOW
    if status == "ACTIVE":
        return at_utc >= effective_start
    return effective_start <= at_utc <= as_utc(end_at)
