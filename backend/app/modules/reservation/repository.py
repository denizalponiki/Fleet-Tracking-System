"""SQLAlchemy queries for the reservation module's own tables (docs/uml/er_diagram.md §3)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.reservation.domain import periods_overlap
from app.modules.reservation.models import LocationModel, ReservationModel

# Same ids as the OpenAPI Location example and the US-18 catalogue.
DESTINATIONS: tuple[tuple[UUID, str, str, int], ...] = (
    (UUID("9c2b0000-0000-4000-8000-00000000c042"), "Konya Campus", "Konya", 200),
    (UUID("9c2b0000-0000-4000-8000-00000000c043"), "Eskisehir Campus", "Eskisehir", 230),
    (UUID("9c2b0000-0000-4000-8000-00000000c044"), "Istanbul Campus", "Istanbul", 450),
)

_BLOCKING = ("CONFIRMED", "ACTIVE")


def ensure_destinations(session: Session) -> None:
    existing = set(session.scalars(select(LocationModel.id)).all())
    for destination_id, name, city, distance in DESTINATIONS:
        if destination_id not in existing:
            session.add(
                LocationModel(id=destination_id, name=name, city=city, distance_km_from_base=distance)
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


def add_reservation(session: Session, reservation: ReservationModel) -> ReservationModel:
    session.add(reservation)
    session.flush()
    return reservation
