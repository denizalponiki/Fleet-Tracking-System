"""Public facade of the reservation module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.reservation.repository import (
    delete_passenger,
    get_passenger,
    get_reservation,
    passenger_count,
)
from app.modules.reservation.service import list_destinations
from app.modules.vehicle import api as vehicle_api
from app.shared.problems import DomainError
from app.shared.security import Role


@dataclass(frozen=True, slots=True)
class LocationView:
    id: UUID
    name: str
    city: str
    distance_km_from_base: int


def list_locations() -> list[LocationView]:
    """Predefined trip destinations and the one-way distance from the main campus (US-18)."""
    return [
        LocationView(
            id=item.id,
            name=item.name,
            city=item.city,
            distance_km_from_base=item.distance_km_from_base,
        )
        for item in list_destinations()
    ]


def seats_available(session: Session, reservation_id: UUID) -> int:
    """Free seats left for passengers: vehicle seats minus the party already on the trip."""
    reservation = get_reservation(session, reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", "No reservation exists with this id.")
    vehicle = vehicle_api.get_vehicle(session, reservation.vehicle_id)
    seat_count = vehicle.seat_count if vehicle is not None else reservation.seats_needed
    return max(seat_count - reservation.seats_needed - passenger_count(session, reservation_id), 0)


def remove_passenger(
    session: Session,
    *,
    reservation_id: UUID,
    passenger_id: UUID,
    actor_id: UUID,
    actor_role: Role,
) -> None:
    """Remove a passenger before the trip starts. The seat is free again."""
    reservation = get_reservation(session, reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", "No reservation exists with this id.")
    allowed = (
        actor_role == Role.FLEET_MANAGER or actor_id == reservation.requester_id or actor_id == passenger_id
    )
    if not allowed:
        raise DomainError(403, "FORBIDDEN", "You cannot remove this passenger.")
    if reservation.status != "CONFIRMED":
        raise DomainError(
            409,
            "INVALID_RESERVATION_STATE",
            "Passengers can only be removed before the trip starts; "
            f"the reservation status is {reservation.status}.",
        )
    passenger = get_passenger(session, reservation_id, passenger_id)
    if passenger is None:
        raise DomainError(404, "NOT_FOUND", "This person is not a passenger on the ride.")
    delete_passenger(session, passenger)
