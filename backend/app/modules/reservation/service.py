"""Use cases of the reservation module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.reservation.domain import Destination, assert_cancellable
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel
from app.modules.reservation.repository import get_reservation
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
class CancelledReservation:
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


def cancel_reservation(
    session: Session,
    *,
    reservation_id: UUID,
    user_id: UUID,
    role: Role,
    reason: str | None = None,
) -> CancelledReservation:
    reservation = get_reservation(session, reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", "No reservation exists with this id.")
    if role != Role.FLEET_MANAGER and reservation.requester_id != user_id:
        raise DomainError(403, "FORBIDDEN", "You can only cancel your own reservations.")
    assert_cancellable(reservation.status)
    vehicle = vehicle_api.get_vehicle(session, reservation.vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", "No vehicle exists with this id.")
    reservation.status = "CANCELLED"
    reservation.cancel_reason = reason
    session.flush()
    passenger_rows = session.scalars(
        select(RidePassengerModel).where(RidePassengerModel.reservation_id == reservation.id)
    ).all()
    passengers: list[PassengerView] = []
    for row in passenger_rows:
        person = identity_api.get_user_summary(session, row.user_id)
        name = person.full_name if person is not None else "Unknown"
        passengers.append(PassengerView(user_id=row.user_id, full_name=name, joined_at=row.joined_at))
    requester = identity_api.get_user_summary(session, reservation.requester_id)
    destination = session.get(LocationModel, reservation.destination_id)
    return CancelledReservation(
        reservation=reservation,
        vehicle=vehicle,
        requester_name=requester.full_name if requester is not None else "Unknown",
        destination_name=destination.name if destination is not None else "Unknown",
        destination_city=destination.city if destination is not None else "Unknown",
        distance_km_from_base=destination.distance_km_from_base if destination is not None else 0,
        passengers=tuple(passengers),
    )
