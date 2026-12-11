"""SQLAlchemy queries and predefined destinations of the reservation module (docs/uml/er_diagram.md §3)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination, periods_overlap
from app.modules.reservation.models import LocationModel, ReservationModel

_BLOCKING = ("CONFIRMED", "ACTIVE")


def list_destinations() -> list[Destination]:
    return list(PREDEFINED_DESTINATIONS)


def ensure_destinations(session: Session) -> None:
    existing = set(session.scalars(select(LocationModel.id)).all())
    for destination in PREDEFINED_DESTINATIONS:
        if destination.id not in existing:
            session.add(
                LocationModel(
                    id=destination.id,
                    name=destination.name,
                    city=destination.city,
                    distance_km_from_base=destination.distance_km_from_base,
                )
            )


def get_destination(session: Session, destination_id: UUID) -> LocationModel | None:
    ensure_destinations(session)
    return session.get(LocationModel, destination_id)


def blocking_reservations(session: Session, vehicle_id: UUID) -> list[ReservationModel]:
    return list(
        session.scalars(
            select(ReservationModel).where(
                ReservationModel.vehicle_id == vehicle_id,
                ReservationModel.status.in_(_BLOCKING),
            )
        ).all()
    )


def find_overlap(
    session: Session, vehicle_id: UUID, start_at: datetime, end_at: datetime
) -> ReservationModel | None:
    for row in blocking_reservations(session, vehicle_id):
        if periods_overlap(row.start_at, row.end_at, start_at, end_at):
            return row
    return None


def has_overlap(session: Session, vehicle_id: UUID, start_at: datetime, end_at: datetime) -> bool:
    return find_overlap(session, vehicle_id, start_at, end_at) is not None


def add_reservation(session: Session, reservation: ReservationModel) -> ReservationModel:
    session.add(reservation)
    session.flush()
    return reservation


def get_reservation(session: Session, reservation_id: UUID) -> ReservationModel | None:
    return session.get(ReservationModel, reservation_id)
