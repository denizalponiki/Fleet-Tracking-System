"""Use cases of the vehicle module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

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
)
from app.modules.vehicle.events import VehicleAddedEvent
from app.modules.vehicle.models import VehicleModel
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


def find_vehicle(session: Session, vehicle_id: UUID) -> Vehicle | None:
    model = repository.get_vehicle(session, vehicle_id)
    return None if model is None else _to_vehicle(model)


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
