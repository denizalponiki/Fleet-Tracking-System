"""SQLAlchemy queries and predefined destinations of the reservation module (docs/uml/er_diagram.md §3)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.reservation.domain import (
    PREDEFINED_DESTINATIONS,
    Destination,
    periods_overlap,
    reservation_covers_timestamp,
)
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel
from app.shared.security import Role

_BLOCKING = ("CONFIRMED", "ACTIVE")
_NON_CANCELLED = ("CONFIRMED", "ACTIVE", "COMPLETED")
SHAREABLE_STATUSES = ("CONFIRMED",)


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


def user_blocking_reservations(session: Session, user_id: UUID) -> list[ReservationModel]:
    joined = select(RidePassengerModel.reservation_id).where(RidePassengerModel.user_id == user_id)
    return list(
        session.scalars(
            select(ReservationModel).where(
                ReservationModel.status.in_(_BLOCKING),
                or_(ReservationModel.requester_id == user_id, ReservationModel.id.in_(joined)),
            )
        ).all()
    )


def find_user_overlap(
    session: Session,
    user_id: UUID,
    start_at: datetime,
    end_at: datetime,
    *,
    exclude_reservation_id: UUID | None = None,
) -> ReservationModel | None:
    for row in user_blocking_reservations(session, user_id):
        if exclude_reservation_id is not None and row.id == exclude_reservation_id:
            continue
        if periods_overlap(row.start_at, row.end_at, start_at, end_at):
            return row
    return None


def has_overlap(session: Session, vehicle_id: UUID, start_at: datetime, end_at: datetime) -> bool:
    return find_overlap(session, vehicle_id, start_at, end_at) is not None


def period_is_free(session: Session, vehicle_id: UUID, start_at: datetime, end_at: datetime) -> bool:
    """A cancelled reservation no longer occupies the vehicle."""
    return not has_overlap(session, vehicle_id, start_at, end_at)


def non_cancelled_reservations(session: Session, vehicle_id: UUID) -> list[ReservationModel]:
    return list(
        session.scalars(
            select(ReservationModel).where(
                ReservationModel.vehicle_id == vehicle_id,
                ReservationModel.status.in_(_NON_CANCELLED),
            )
        ).all()
    )


def has_reservation_at(session: Session, vehicle_id: UUID, at: datetime) -> bool:
    return any(
        reservation_covers_timestamp(row.status, row.start_at, row.end_at, at)
        for row in non_cancelled_reservations(session, vehicle_id)
    )


def add_reservation(session: Session, reservation: ReservationModel) -> ReservationModel:
    session.add(reservation)
    session.flush()
    return reservation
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


def shareable_reservations(
    session: Session, destination_id: UUID
) -> list[tuple[ReservationModel, LocationModel, int]]:
    joined_count = (
        select(func.count())
        .select_from(RidePassengerModel)
        .where(RidePassengerModel.reservation_id == ReservationModel.id)
        .correlate(ReservationModel)
        .scalar_subquery()
    )
    stmt = (
        select(ReservationModel, LocationModel, joined_count)
        .join(LocationModel, LocationModel.id == ReservationModel.destination_id)
        .where(
            ReservationModel.destination_id == destination_id,
            ReservationModel.allow_ride_sharing.is_(True),
            ReservationModel.status.in_(SHAREABLE_STATUSES),
        )
    )
    return list(session.execute(stmt).all())
