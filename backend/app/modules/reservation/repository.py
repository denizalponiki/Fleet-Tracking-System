"""Queries for removing a passenger from a ride (US-25) and predefined destinations (US-18)."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination
from app.modules.reservation.models import ReservationModel, RidePassengerModel


def list_destinations() -> list[Destination]:
    return list(PREDEFINED_DESTINATIONS)


def get_reservation(session: Session, reservation_id: UUID) -> ReservationModel | None:
    return session.get(ReservationModel, reservation_id)


def get_passenger(session: Session, reservation_id: UUID, user_id: UUID) -> RidePassengerModel | None:
    return session.get(RidePassengerModel, (reservation_id, user_id))


def passenger_count(session: Session, reservation_id: UUID) -> int:
    total = session.scalar(
        select(func.count())
        .select_from(RidePassengerModel)
        .where(RidePassengerModel.reservation_id == reservation_id)
    )
    return int(total or 0)


def delete_passenger(session: Session, passenger: RidePassengerModel) -> None:
    session.delete(passenger)
    session.flush()
