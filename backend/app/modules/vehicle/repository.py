"""SQLAlchemy queries for the vehicle module's own tables (docs/uml/er_diagram.md §3)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.vehicle.models import VehicleModel


def plate_exists(session: Session, plate: str) -> bool:
    return session.scalar(select(VehicleModel.id).where(VehicleModel.plate == plate)) is not None


def add_vehicle(session: Session, vehicle: VehicleModel) -> None:
    session.add(vehicle)
    session.flush()


def get_vehicle(session: Session, vehicle_id: UUID) -> VehicleModel | None:
    return session.get(VehicleModel, vehicle_id)
