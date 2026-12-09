"""SQLAlchemy queries for the vehicle module's own tables (docs/uml/er_diagram.md §3)."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.vehicle.models import VehicleModel, VehicleStatusChangeModel


def plate_exists(session: Session, plate: str) -> bool:
    return session.scalar(select(VehicleModel.id).where(VehicleModel.plate == plate)) is not None


def add_vehicle(session: Session, vehicle: VehicleModel) -> None:
    session.add(vehicle)
    session.flush()


def get_vehicle(session: Session, vehicle_id: UUID) -> VehicleModel | None:
    return session.get(VehicleModel, vehicle_id)


def get_vehicle_for_update(session: Session, vehicle_id: UUID) -> VehicleModel | None:
    """The vehicle, locked until the transaction ends so two requests cannot change it at once."""
    return session.get(VehicleModel, vehicle_id, with_for_update=True)


def add_status_change(session: Session, change: VehicleStatusChangeModel) -> None:
    session.add(change)
    session.flush()


def list_vehicles(session: Session) -> list[VehicleModel]:
    return list(session.scalars(select(VehicleModel).order_by(VehicleModel.plate)))


def find_vehicles(
    session: Session,
    status: str | None,
    vehicle_type: str | None,
    min_seats: int | None,
    page: int,
    size: int,
) -> tuple[list[VehicleModel], int]:
    """One page of the vehicles that match every given filter, and their total number."""
    filters = []
    if status is not None:
        filters.append(VehicleModel.status == status)
    if vehicle_type is not None:
        filters.append(VehicleModel.vehicle_type == vehicle_type)
    if min_seats is not None:
        filters.append(VehicleModel.seat_count >= min_seats)

    total = session.scalar(select(func.count()).select_from(VehicleModel).where(*filters)) or 0
    stmt = select(VehicleModel).where(*filters).order_by(VehicleModel.plate).offset(page * size).limit(size)
    return list(session.scalars(stmt)), total
