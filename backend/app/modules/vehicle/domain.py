"""Entities, value objects and business rules of the vehicle module. Raise app.shared.problems.DomainError with an ErrorCode."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from app.shared.problems import DomainError


class VehicleType(StrEnum):
    SEDAN = "SEDAN"
    HATCHBACK = "HATCHBACK"
    SUV = "SUV"
    MINIBUS = "MINIBUS"
    VAN = "VAN"
    PICKUP = "PICKUP"


class FuelType(StrEnum):
    GASOLINE = "GASOLINE"
    DIESEL = "DIESEL"
    HYBRID = "HYBRID"
    ELECTRIC = "ELECTRIC"


class VehicleStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    IN_USE = "IN_USE"
    IN_MAINTENANCE = "IN_MAINTENANCE"
    OUT_OF_SERVICE = "OUT_OF_SERVICE"


class LicenseClass(StrEnum):
    """Same values as in the identity module, which this module must not import (ADR-002 rule 3)."""

    B = "B"
    BE = "BE"
    C1 = "C1"
    C = "C"
    D1 = "D1"
    D = "D"


@dataclass(frozen=True, kw_only=True)
class NewVehicle:
    plate: str
    vehicle_type: VehicleType
    seat_count: int
    fuel_type: FuelType
    tank_capacity_liters: Decimal
    required_license_class: LicenseClass
    odometer_km: int
    brand_model: str | None = None
    model_year: int | None = None


@dataclass(frozen=True, kw_only=True)
class Vehicle(NewVehicle):
    id: UUID
    status: VehicleStatus


@dataclass(frozen=True, kw_only=True)
class MaintenanceSummary:
    """The most critical maintenance rule of a vehicle, calculated by the maintenance module."""

    overall_status: str
    next_rule_code: str | None = None
    remaining_km: int | None = None
    remaining_days: int | None = None


# The allowed transitions of docs/uml/state_diagrams.md §1; every other change is rejected.
ALLOWED_TRANSITIONS: frozenset[tuple[VehicleStatus, VehicleStatus]] = frozenset(
    {
        (VehicleStatus.AVAILABLE, VehicleStatus.IN_USE),
        (VehicleStatus.IN_USE, VehicleStatus.AVAILABLE),
        (VehicleStatus.IN_USE, VehicleStatus.IN_MAINTENANCE),
        (VehicleStatus.IN_USE, VehicleStatus.OUT_OF_SERVICE),
        (VehicleStatus.AVAILABLE, VehicleStatus.IN_MAINTENANCE),
        (VehicleStatus.AVAILABLE, VehicleStatus.OUT_OF_SERVICE),
        (VehicleStatus.OUT_OF_SERVICE, VehicleStatus.IN_MAINTENANCE),
        (VehicleStatus.IN_MAINTENANCE, VehicleStatus.AVAILABLE),
    }
)


# The transitions a person may request with POST /vehicles/{id}/status; handover and maintenance records do the rest.
MANUAL_TRANSITIONS: frozenset[tuple[VehicleStatus, VehicleStatus]] = frozenset(
    {
        (VehicleStatus.AVAILABLE, VehicleStatus.IN_MAINTENANCE),
        (VehicleStatus.AVAILABLE, VehicleStatus.OUT_OF_SERVICE),
        (VehicleStatus.OUT_OF_SERVICE, VehicleStatus.IN_MAINTENANCE),
    }
)


def parse_status(value: str) -> VehicleStatus:
    try:
        return VehicleStatus(value)
    except ValueError:
        raise DomainError(
            400,
            "VALIDATION_ERROR",
            f"Unknown vehicle status: {value}.",
            errors=[{"field": "status", "message": f"Must be one of {', '.join(VehicleStatus)}."}],
        ) from None


def ensure_transition_allowed(from_status: VehicleStatus, to_status: VehicleStatus) -> None:
    """409 INVALID_STATUS_TRANSITION for a change the state machine does not allow."""
    if (from_status, to_status) not in ALLOWED_TRANSITIONS:
        raise DomainError(
            409,
            "INVALID_STATUS_TRANSITION",
            f"A vehicle that is {from_status} cannot be set to {to_status}.",
        )


def ensure_manual_transition_allowed(from_status: VehicleStatus, to_status: VehicleStatus) -> None:
    """US-09: 409 INVALID_STATUS_TRANSITION for a change that only handover or a maintenance record may make."""
    if (from_status, to_status) not in MANUAL_TRANSITIONS:
        raise DomainError(
            409,
            "INVALID_STATUS_TRANSITION",
            f"A vehicle that is {from_status} cannot be set to {to_status} manually.",
        )


def ensure_odometer_not_decreased(current_km: int, new_km: int) -> None:
    """422 ODOMETER_DECREASED: the recorded mileage never goes backwards."""
    if new_km < current_km:
        raise DomainError(
            422,
            "ODOMETER_DECREASED",
            f"The new mileage ({new_km:,} km) cannot be lower than "
            f"the vehicle's recorded mileage ({current_km:,} km).",
        )


def vehicle_not_found_error(vehicle_id: UUID) -> DomainError:
    return DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")


def duplicate_plate_error(plate: str) -> DomainError:
    return DomainError(409, "DUPLICATE_PLATE", f"A vehicle with plate {plate} is already in the fleet.")
