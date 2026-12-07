"""Entities, value objects and business rules of the reservation module.

Recommendation checks run in the order fixed by docs/openapi.yaml `getVehicleRecommendations`:
seat capacity, driver licence, calendar conflict, maintenance, then scoring.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.shared.problems import DomainError

MAINTENANCE_BLOCK_CODES = frozenset({"MAINTENANCE_DUE", "MAINTENANCE_DUE_SOON"})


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


def validate_trip_window(start_at: datetime, end_at: datetime) -> None:
    if end_at <= start_at:
        raise DomainError(
            400,
            "VALIDATION_ERROR",
            "1 field is invalid.",
            errors=[{"field": "endAt", "message": "endAt must be after startAt."}],
        )


def periods_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    """Half-open ranges [start, end). A trip that starts when another ends does not overlap."""
    return start_a < end_b and start_b < end_a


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
