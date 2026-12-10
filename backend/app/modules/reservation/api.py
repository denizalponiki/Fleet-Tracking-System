"""Public facade of the reservation module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel
from app.modules.reservation.service import list_destinations
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.problems import DomainError


@dataclass(frozen=True, slots=True)
class LocationView:
    id: UUID
    name: str
    city: str
    distance_km_from_base: int


@dataclass(frozen=True, slots=True)
class PassengerSeat:
    user_id: UUID
    full_name: str
    joined_at: datetime


@dataclass(frozen=True, slots=True)
class JoinedRide:
    id: UUID
    requester_id: UUID
    requester_name: str
    destination_id: UUID
    destination_name: str
    destination_city: str
    distance_km_from_base: int
    purpose: str
    start_at: datetime
    end_at: datetime
    estimated_km: int
    seats_needed: int
    seats_available: int
    allow_ride_sharing: bool
    status: str
    created_at: datetime
    vehicle: VehicleSummaryDTO
    passengers: tuple[PassengerSeat, ...]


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


def join_ride(session: Session, reservation_id: UUID, user_id: UUID) -> JoinedRide:
    """Add the signed-in user as a passenger when the ride still has a free seat."""
    reservation = session.scalar(
        select(ReservationModel).where(ReservationModel.id == reservation_id).with_for_update()
    )
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", "No reservation exists with this id.")
    if reservation.status != "CONFIRMED":
        raise DomainError(
            409,
            "INVALID_RESERVATION_STATE",
            "Passengers can only join a confirmed reservation; "
            f"the reservation status is {reservation.status}.",
        )
    if not reservation.allow_ride_sharing:
        raise DomainError(409, "INVALID_RESERVATION_STATE", "This reservation is closed to ride sharing.")
    if user_id == reservation.requester_id:
        raise DomainError(409, "ALREADY_JOINED", "You are already the driver of this ride.")
    rows = list(
        session.scalars(
            select(RidePassengerModel).where(RidePassengerModel.reservation_id == reservation_id)
        ).all()
    )
    if any(row.user_id == user_id for row in rows):
        raise DomainError(409, "ALREADY_JOINED", "You are already a passenger on this ride.")
    vehicle = vehicle_api.get_vehicle(session, reservation.vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", "No vehicle exists with this id.")
    free = vehicle.seat_count - reservation.seats_needed - len(rows)
    if free < 1:
        raise DomainError(
            422,
            "SEAT_CAPACITY_EXCEEDED",
            f"{vehicle.plate} is full ({vehicle.seat_count}/{vehicle.seat_count}).",
        )
    session.add(
        RidePassengerModel(reservation_id=reservation.id, user_id=user_id, joined_at=datetime.now(UTC))
    )
    session.flush()
    passengers = _passengers(session, reservation.id)
    requester = identity_api.get_user_summary(session, reservation.requester_id)
    destination = session.get(LocationModel, reservation.destination_id)
    taken = reservation.seats_needed + len(passengers)
    return JoinedRide(
        id=reservation.id,
        requester_id=reservation.requester_id,
        requester_name=requester.full_name if requester is not None else "Unknown",
        destination_id=reservation.destination_id,
        destination_name=destination.name if destination is not None else "Unknown",
        destination_city=destination.city if destination is not None else "Unknown",
        distance_km_from_base=destination.distance_km_from_base if destination is not None else 0,
        purpose=reservation.purpose,
        start_at=reservation.start_at,
        end_at=reservation.end_at,
        estimated_km=reservation.estimated_km,
        seats_needed=reservation.seats_needed,
        seats_available=max(vehicle.seat_count - taken, 0),
        allow_ride_sharing=reservation.allow_ride_sharing,
        status=reservation.status,
        created_at=reservation.created_at,
        vehicle=vehicle,
        passengers=passengers,
    )


def _passengers(session: Session, reservation_id: UUID) -> tuple[PassengerSeat, ...]:
    rows = session.scalars(
        select(RidePassengerModel).where(RidePassengerModel.reservation_id == reservation_id)
    ).all()
    seats: list[PassengerSeat] = []
    for row in rows:
        person = identity_api.get_user_summary(session, row.user_id)
        seats.append(
            PassengerSeat(
                user_id=row.user_id,
                full_name=person.full_name if person is not None else "Unknown",
                joined_at=row.joined_at,
            )
        )
    return tuple(seats)
