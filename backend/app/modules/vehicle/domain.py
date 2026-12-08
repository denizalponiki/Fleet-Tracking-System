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


def vehicle_not_found_error(vehicle_id: UUID) -> DomainError:
    return DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")


def duplicate_plate_error(plate: str) -> DomainError:
    return DomainError(409, "DUPLICATE_PLATE", f"A vehicle with plate {plate} is already in the fleet.")
