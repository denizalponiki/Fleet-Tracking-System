"""Queries for rides that can be shared (US-23) and predefined destinations (US-18)."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel

SHAREABLE_STATUSES = ("CONFIRMED", "ACTIVE")


def list_destinations() -> list[Destination]:
    return list(PREDEFINED_DESTINATIONS)


def shareable_reservations(
    session: Session, destination_id: UUID
) -> list[tuple[ReservationModel, LocationModel, int]]:
    passenger_count = (
        select(func.count())
        .select_from(RidePassengerModel)
        .where(RidePassengerModel.reservation_id == ReservationModel.id)
        .correlate(ReservationModel)
        .scalar_subquery()
    )
    stmt = (
        select(ReservationModel, LocationModel, passenger_count)
        .join(LocationModel, LocationModel.id == ReservationModel.destination_id)
        .where(
            ReservationModel.destination_id == destination_id,
            ReservationModel.allow_ride_sharing.is_(True),
            ReservationModel.status.in_(SHAREABLE_STATUSES),
        )
    )
    return list(session.execute(stmt).all())
