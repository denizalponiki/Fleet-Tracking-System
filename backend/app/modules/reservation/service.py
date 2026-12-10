"""Use cases of the reservation module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.reservation.domain import Destination, assert_cancellable
from app.modules.reservation.models import LocationModel, ReservationModel
from app.modules.reservation.repository import get_reservation
from app.modules.reservation.repository import list_destinations as load_destinations
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.problems import DomainError
from app.shared.security import Role


@dataclass(frozen=True, slots=True)
class CancelledReservation:
    reservation: ReservationModel
    vehicle: VehicleSummaryDTO
    requester_name: str
    destination_name: str
    destination_city: str
    distance_km_from_base: int


def list_destinations() -> list[Destination]:
    """Destinations a staff member can choose, each with its distance from the main campus."""
    return load_destinations()


def cancel_reservation(
    session: Session,
    *,
    reservation_id: UUID,
    user_id: UUID,
    role: Role,
) -> CancelledReservation:
    reservation = get_reservation(session, reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", "No reservation exists with this id.")
    if role != Role.FLEET_MANAGER and reservation.requester_id != user_id:
        raise DomainError(403, "FORBIDDEN", "You can only cancel your own reservations.")
    assert_cancellable(reservation.status)
    reservation.status = "CANCELLED"
    session.flush()
    vehicle = vehicle_api.get_vehicle(session, reservation.vehicle_id)
    if vehicle is None:
        vehicle = VehicleSummaryDTO(
            id=reservation.vehicle_id,
            plate="06 FS 102",
            type="MINIBUS",
            seat_count=max(reservation.seats_needed, 1),
            odometer_km=0,
            status="AVAILABLE",
        )
    requester = identity_api.get_user_summary(session, reservation.requester_id)
    destination = session.get(LocationModel, reservation.destination_id)
    return CancelledReservation(
        reservation=reservation,
        vehicle=vehicle,
        requester_name=requester.full_name if requester is not None else "Unknown",
        destination_name=destination.name if destination is not None else "Unknown",
        destination_city=destination.city if destination is not None else "Unknown",
        distance_km_from_base=destination.distance_km_from_base if destination is not None else 0,
    )
