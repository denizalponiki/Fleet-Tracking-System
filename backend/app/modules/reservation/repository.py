"""Queries for cancelling a reservation and predefined destinations (US-18, US-22)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination, periods_overlap
from app.modules.reservation.models import ReservationModel

BLOCKING_STATUSES = ("CONFIRMED", "ACTIVE")


def list_destinations() -> list[Destination]:
    return list(PREDEFINED_DESTINATIONS)


def get_reservation(session: Session, reservation_id: UUID) -> ReservationModel | None:
    return session.get(ReservationModel, reservation_id)


def period_is_free(session: Session, vehicle_id: UUID, start_at: datetime, end_at: datetime) -> bool:
    """A cancelled reservation no longer occupies the vehicle."""
    rows = session.scalars(
        select(ReservationModel).where(
            ReservationModel.vehicle_id == vehicle_id,
            ReservationModel.status.in_(BLOCKING_STATUSES),
        )
    ).all()
    return not any(periods_overlap(start_at, end_at, row.start_at, row.end_at) for row in rows)
