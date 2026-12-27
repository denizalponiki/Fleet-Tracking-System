"""Public facade of the vehicle module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.vehicle import service
from app.modules.vehicle.domain import MaintenanceSummary, Vehicle
from app.modules.vehicle.events import VehicleAddedEvent, VehiclesReadEvent
from app.modules.vehicle.models import VehicleModel, VehicleStatusChangeModel


@dataclass(frozen=True, slots=True)
class VehicleSummaryDTO:
    id: UUID
    plate: str
    type: str
    seat_count: int
    odometer_km: int
    status: str
    required_license_class: str = "B"  # default for callers that build a summary; get_vehicle always sets it


def get_vehicle(session: Session, vehicle_id: UUID) -> VehicleSummaryDTO | None:
    """Return the vehicle, or None if it does not exist."""
    vehicle = service.find_vehicle(session, vehicle_id)
    return None if vehicle is None else _to_summary(vehicle)


def list_vehicles(session: Session) -> list[VehicleSummaryDTO]:
    """Return every vehicle in every status, ordered by plate (US-19)."""
    return [_to_summary(vehicle) for vehicle in service.list_fleet(session)]


def _to_summary(vehicle: Vehicle) -> VehicleSummaryDTO:
    return VehicleSummaryDTO(
        id=vehicle.id,
        plate=vehicle.plate,
        type=vehicle.vehicle_type.value,
        seat_count=vehicle.seat_count,
        odometer_km=vehicle.odometer_km,
        status=vehicle.status.value,
        required_license_class=vehicle.required_license_class.value,
    )


def change_vehicle_status(
    session: Session,
    vehicle_id: UUID,
    to_status: str,
    *,
    reason: str,
    changed_by: UUID | None = None,
) -> None:
    """Move the vehicle to `to_status` (a VehicleStatus value) and record the change.

    Allowed transitions: docs/uml/state_diagrams.md §1. Raises DomainError 404 NOT_FOUND,
    400 VALIDATION_ERROR for an unknown status, 409 INVALID_STATUS_TRANSITION otherwise.
    `reason` is 3 to 300 characters; `changed_by` is None when the system decides.
    """
    service.change_status(session, vehicle_id, to_status, reason, changed_by)


def update_odometer(session: Session, vehicle_id: UUID, odometer_km: int) -> None:
    """Set the vehicle's mileage. Raises 404 NOT_FOUND, or 422 ODOMETER_DECREASED if it would go down."""
    service.update_odometer(session, vehicle_id, odometer_km)


def get_required_license_class(session: Session, vehicle_id: UUID) -> str | None:
    """Licence class needed to drive the vehicle, or None if it does not exist (US-05)."""
    vehicle = service.find_vehicle(session, vehicle_id)
    return None if vehicle is None else vehicle.required_license_class.value


def get_tank_capacity_liters(session: Session, vehicle_id: UUID) -> Decimal | None:
    """Tank capacity of the vehicle, or None if it does not exist (US-29)."""
    vehicle = service.find_vehicle(session, vehicle_id)
    return None if vehicle is None else vehicle.tank_capacity_liters


__all__ = [
    "FleetVehicle",
    "report_fleet",
    "status_history",
    "MaintenanceSummary",
    "VehicleAddedEvent",
    "VehicleSummaryDTO",
    "VehiclesReadEvent",
    "change_vehicle_status",
    "get_required_license_class",
    "get_tank_capacity_liters",
    "get_vehicle",
    "list_vehicles",
    "update_odometer",
]


@dataclass(frozen=True, slots=True)
class FleetVehicle:
    id: UUID
    plate: str
    fuel_type: str
    status: str
    created_at: datetime


def report_fleet(session: Session, vehicle_id: UUID | None) -> list[FleetVehicle]:
    v = VehicleModel
    query = select(v.id, v.plate, v.fuel_type, v.status, v.created_at).order_by(v.plate)
    if vehicle_id is not None:
        query = query.where(v.id == vehicle_id)
    return [FleetVehicle(*row) for row in session.execute(query)]


def status_history(session: Session, start: datetime) -> list[tuple[UUID, datetime, str, str]]:
    """Include subsequent changes so past status can be reconstructed from today's snapshot."""
    c = VehicleStatusChangeModel
    query = (
        select(c.vehicle_id, c.changed_at, c.from_status, c.to_status)
        .where(c.changed_at >= start)
        .order_by(c.changed_at, c.id)
    )
    return [tuple(row) for row in session.execute(query)]
