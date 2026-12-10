"""Queries for listing and opening reservations (US-21) and predefined destinations (US-18)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel
from app.shared.security import Role

KONYA_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")


def list_destinations() -> list[Destination]:
    return list(PREDEFINED_DESTINATIONS)


def ensure_konya(session: Session) -> LocationModel:
    row = session.get(LocationModel, KONYA_ID)
    if row is None:
        row = LocationModel(id=KONYA_ID, name="Konya Campus", city="Konya", distance_km_from_base=200)
        session.add(row)
        session.flush()
    return row


def passenger_ids(session: Session, reservation_id: UUID) -> set[UUID]:
    return set(
        session.scalars(
            select(RidePassengerModel.user_id).where(RidePassengerModel.reservation_id == reservation_id)
        ).all()
    )


def can_view(reservation: ReservationModel, user_id: UUID, role: Role, passengers: set[UUID]) -> bool:
    if role == Role.FLEET_MANAGER:
        return True
    return reservation.requester_id == user_id or user_id in passengers


def list_visible(
    session: Session,
    *,
    user_id: UUID,
    role: Role,
    status: str | None,
    vehicle_id: UUID | None,
    start_from: datetime | None,
    end_to: datetime | None,
    page: int,
    size: int,
) -> tuple[list[ReservationModel], int]:
    filters = []
    if role != Role.FLEET_MANAGER:
        joined = select(RidePassengerModel.reservation_id).where(RidePassengerModel.user_id == user_id)
        filters.append(or_(ReservationModel.requester_id == user_id, ReservationModel.id.in_(joined)))
    if status is not None:
        filters.append(ReservationModel.status == status)
    if vehicle_id is not None:
        filters.append(ReservationModel.vehicle_id == vehicle_id)
    if start_from is not None:
        filters.append(ReservationModel.end_at >= start_from)
    if end_to is not None:
        filters.append(ReservationModel.start_at <= end_to)
    count_stmt = select(func.count()).select_from(ReservationModel)
    rows_stmt = select(ReservationModel).order_by(ReservationModel.start_at.desc())
    for condition in filters:
        count_stmt = count_stmt.where(condition)
        rows_stmt = rows_stmt.where(condition)
    total = session.scalar(count_stmt) or 0
    rows = list(session.scalars(rows_stmt.offset(page * size).limit(size)).all())
    return rows, total


def get_reservation(session: Session, reservation_id: UUID) -> ReservationModel | None:
    return session.get(ReservationModel, reservation_id)
