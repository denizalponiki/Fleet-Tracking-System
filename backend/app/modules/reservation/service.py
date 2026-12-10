"""Use cases of the reservation module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.reservation.domain import Destination
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel
from app.modules.reservation.repository import can_view, get_reservation, list_visible, passenger_ids
from app.modules.reservation.repository import list_destinations as load_destinations
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.problems import DomainError
from app.shared.security import Role


@dataclass(frozen=True, slots=True)
class PassengerView:
    user_id: UUID
    full_name: str
    joined_at: datetime


@dataclass(frozen=True, slots=True)
class ReservationView:
    reservation: ReservationModel
    vehicle: VehicleSummaryDTO
    requester_name: str
    destination_name: str
    destination_city: str
    distance_km_from_base: int
    passengers: tuple[PassengerView, ...]


def list_destinations() -> list[Destination]:
    """Destinations a staff member can choose, each with its distance from the main campus."""
    return load_destinations()


def _vehicle(session: Session, vehicle_id: UUID) -> VehicleSummaryDTO:
    found = vehicle_api.get_vehicle(session, vehicle_id)
    if found is None:
        raise DomainError(404, "NOT_FOUND", "No vehicle exists with this id.")
    return found


def _view(session: Session, reservation: ReservationModel) -> ReservationView:
    destination = session.get(LocationModel, reservation.destination_id)
    requester = identity_api.get_user_summary(session, reservation.requester_id)
    passenger_rows = session.scalars(
        select(RidePassengerModel).where(RidePassengerModel.reservation_id == reservation.id)
    ).all()
    passengers = []
    for row in passenger_rows:
        person = identity_api.get_user_summary(session, row.user_id)
        name = person.full_name if person is not None else "Unknown"
        passengers.append(PassengerView(user_id=row.user_id, full_name=name, joined_at=row.joined_at))
    return ReservationView(
        reservation=reservation,
        vehicle=_vehicle(session, reservation.vehicle_id),
        requester_name=requester.full_name if requester is not None else "Unknown",
        destination_name=destination.name if destination is not None else "Unknown",
        destination_city=destination.city if destination is not None else "Unknown",
        distance_km_from_base=destination.distance_km_from_base if destination is not None else 0,
        passengers=tuple(passengers),
    )


def list_reservations(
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
) -> tuple[list[ReservationView], int]:
    rows, total = list_visible(
        session,
        user_id=user_id,
        role=role,
        status=status,
        vehicle_id=vehicle_id,
        start_from=start_from,
        end_to=end_to,
        page=page,
        size=size,
    )
    return [_view(session, row) for row in rows], total


def open_reservation(session: Session, *, reservation_id: UUID, user_id: UUID, role: Role) -> ReservationView:
    reservation = get_reservation(session, reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", "No reservation exists with this id.")
    riders = passenger_ids(session, reservation.id)
    if not can_view(reservation, user_id, role, riders):
        raise DomainError(403, "FORBIDDEN", "You can only open your own reservations.")
    return _view(session, reservation)
