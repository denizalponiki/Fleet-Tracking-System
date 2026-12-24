"""Use cases of the vehicle module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from collections.abc import Mapping
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.vehicle import repository
from app.modules.vehicle.domain import (
    FuelType,
    LicenseClass,
    MaintenanceSummary,
    NewVehicle,
    Vehicle,
    VehicleStatus,
    VehicleType,
    duplicate_plate_error,
    ensure_manual_transition_allowed,
    ensure_odometer_not_decreased,
    ensure_transition_allowed,
    parse_status,
    vehicle_not_found_error,
)
from app.modules.vehicle.events import VehicleAddedEvent, VehiclesReadEvent
from app.modules.vehicle.models import VehicleModel, VehicleStatusChangeModel
from app.shared.events import bus

# Name of the unique constraint on vehicle.plate in PostgreSQL, and of the column in SQLite (tests).
_PLATE_CONSTRAINTS = ("vehicle_plate_key", "vehicle.plate")


def add_vehicle(session: Session, new: NewVehicle) -> tuple[Vehicle, MaintenanceSummary]:
    """US-07: add an AVAILABLE vehicle and start its maintenance plans in the same transaction."""
    if repository.plate_exists(session, new.plate):
        raise duplicate_plate_error(new.plate)

    model = VehicleModel(
        id=uuid4(),
        plate=new.plate,
        brand_model=new.brand_model,
        vehicle_type=new.vehicle_type.value,
        seat_count=new.seat_count,
        fuel_type=new.fuel_type.value,
        tank_capacity_liters=new.tank_capacity_liters,
        required_license_class=new.required_license_class.value,
        odometer_km=new.odometer_km,
        model_year=new.model_year,
        status=VehicleStatus.AVAILABLE.value,
    )
    try:
        repository.add_vehicle(session, model)
    except IntegrityError as exc:
        # Another request added the same plate after the check above.
        if any(name in str(exc.orig) for name in _PLATE_CONSTRAINTS):
            raise duplicate_plate_error(new.plate) from exc
        raise

    [maintenance] = bus.publish(
        VehicleAddedEvent(vehicle_id=model.id, odometer_km=model.odometer_km), session
    )
    return _to_vehicle(model), maintenance


def change_status(
    session: Session, vehicle_id: UUID, to_status: str, reason: str, changed_by: UUID | None
) -> None:
    """Apply one transition of docs/uml/state_diagrams.md §1 and record it in vehicle_status_change."""
    target = parse_status(to_status)
    model = repository.get_vehicle_for_update(session, vehicle_id)
    if model is None:
        raise vehicle_not_found_error(vehicle_id)
    current = VehicleStatus(model.status)
    ensure_transition_allowed(current, target)
    model.status = target.value
    repository.add_status_change(
        session,
        VehicleStatusChangeModel(
            vehicle_id=vehicle_id,
            from_status=current.value,
            to_status=target.value,
            reason=reason,
            changed_by=changed_by,
        ),
    )


def change_status_manually(
    session: Session, vehicle_id: UUID, to_status: VehicleStatus, reason: str, changed_by: UUID
) -> tuple[Vehicle, MaintenanceSummary]:
    """US-09: a status change requested by a fleet manager or a maintenance officer."""
    model = repository.get_vehicle_for_update(session, vehicle_id)
    if model is None:
        raise vehicle_not_found_error(vehicle_id)
    ensure_manual_transition_allowed(VehicleStatus(model.status), to_status)
    change_status(session, vehicle_id, to_status, reason, changed_by)
    return get_vehicle_details(session, vehicle_id)


def update_details(
    session: Session, vehicle_id: UUID, changes: Mapping[str, Any]
) -> tuple[Vehicle, MaintenanceSummary]:
    """US-09: change the given columns; mileage and status are never among them."""
    model = repository.get_vehicle_for_update(session, vehicle_id)
    if model is None:
        raise vehicle_not_found_error(vehicle_id)
    for column, value in changes.items():
        setattr(model, column, value)
    session.flush()
    return get_vehicle_details(session, vehicle_id)


def update_odometer(session: Session, vehicle_id: UUID, odometer_km: int) -> None:
    """Record a new mileage (pickup and return); it may stay the same but never decrease."""
    model = repository.get_vehicle_for_update(session, vehicle_id)
    if model is None:
        raise vehicle_not_found_error(vehicle_id)
    ensure_odometer_not_decreased(model.odometer_km, odometer_km)
    model.odometer_km = odometer_km
    session.flush()


def find_vehicle(session: Session, vehicle_id: UUID) -> Vehicle | None:
    model = repository.get_vehicle(session, vehicle_id)
    return None if model is None else _to_vehicle(model)


def list_fleet(session: Session) -> list[Vehicle]:
    """Every vehicle, for the other modules."""
    return [_to_vehicle(model) for model in repository.list_vehicles(session)]


def list_vehicles(
    session: Session,
    status: VehicleStatus | None,
    vehicle_type: VehicleType | None,
    min_seats: int | None,
    page: int,
    size: int,
) -> tuple[list[tuple[Vehicle, MaintenanceSummary]], int]:
    """US-08: one page of vehicles with their maintenance summaries, and the total number."""
    models, total = repository.find_vehicles(session, status, vehicle_type, min_seats, page, size)
    return _with_maintenance(session, [_to_vehicle(model) for model in models]), total


def get_vehicle_details(session: Session, vehicle_id: UUID) -> tuple[Vehicle, MaintenanceSummary]:
    """US-08: one vehicle with its maintenance summary."""
    vehicle = find_vehicle(session, vehicle_id)
    if vehicle is None:
        raise vehicle_not_found_error(vehicle_id)
    return _with_maintenance(session, [vehicle])[0]


def _with_maintenance(session: Session, vehicles: list[Vehicle]) -> list[tuple[Vehicle, MaintenanceSummary]]:
    event = VehiclesReadEvent(odometer_km_by_vehicle={v.id: v.odometer_km for v in vehicles})
    [summaries] = bus.publish(event, session)
    return [(vehicle, summaries[vehicle.id]) for vehicle in vehicles]


def _to_vehicle(model: VehicleModel) -> Vehicle:
    return Vehicle(
        id=model.id,
        plate=model.plate,
        brand_model=model.brand_model,
        vehicle_type=VehicleType(model.vehicle_type),
        seat_count=model.seat_count,
        fuel_type=FuelType(model.fuel_type),
        tank_capacity_liters=model.tank_capacity_liters,
        required_license_class=LicenseClass(model.required_license_class),
        odometer_km=model.odometer_km,
        model_year=model.model_year,
        status=VehicleStatus(model.status),
    )
