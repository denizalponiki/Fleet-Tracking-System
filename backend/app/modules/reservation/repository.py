"""SQLAlchemy queries and predefined destinations of the reservation module (docs/uml/er_diagram.md §3)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination, periods_overlap
from app.modules.reservation.models import ReservationModel

_BLOCKING_STATUSES = ("CONFIRMED", "ACTIVE")


def list_destinations() -> list[Destination]:
    return list(PREDEFINED_DESTINATIONS)


def has_overlap(session: Session, vehicle_id: UUID, start_at: datetime, end_at: datetime) -> bool:
    rows = session.scalars(
        select(ReservationModel).where(
            ReservationModel.vehicle_id == vehicle_id,
            ReservationModel.status.in_(_BLOCKING_STATUSES),
        )
    ).all()
    return any(periods_overlap(row.start_at, row.end_at, start_at, end_at) for row in rows)
