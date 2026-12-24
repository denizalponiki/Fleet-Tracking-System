"""Public facade of the reservation module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.reservation import service
from app.modules.reservation.domain import as_utc
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel
from app.modules.reservation.repository import (
    delete_passenger,
    find_user_overlap,
    get_passenger,
    passenger_count,
    shareable_reservations,
)
from app.modules.reservation.repository import has_reservation_at as _has_reservation_at
from app.modules.reservation.service import Recommendation
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.problems import DomainError
from app.shared.security import Role


@dataclass(frozen=True, slots=True)
class LocationView:
    id: UUID
    name: str
    city: str
    distance_km_from_base: int


@dataclass(frozen=True, slots=True)
class ReservationSummaryDTO:
    """Fields handover and other modules need from a reservation (SD-5, SD-6)."""

    id: UUID
    vehicle_id: UUID
    requester_id: UUID
    status: str
    estimated_km: int
    start_at: datetime


@dataclass(frozen=True, slots=True)
class RideOffer:
    reservation_id: UUID
    vehicle: VehicleSummaryDTO
    driver_id: UUID
    driver_name: str
    destination_id: UUID
    destination_name: str
    destination_city: str
    distance_km_from_base: int
    start_at: datetime
    end_at: datetime
    seats_available: int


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


def _to_summary(reservation: ReservationModel) -> ReservationSummaryDTO:
    return ReservationSummaryDTO(
        id=reservation.id,
        vehicle_id=reservation.vehicle_id,
        requester_id=reservation.requester_id,
        status=reservation.status,
        estimated_km=reservation.estimated_km,
        start_at=as_utc(reservation.start_at),
    )


def list_locations() -> list[LocationView]:
    """Predefined trip destinations and the one-way distance from the main campus (US-18)."""
    return [
        LocationView(
            id=item.id,
            name=item.name,
            city=item.city,
            distance_km_from_base=item.distance_km_from_base,
        )
        for item in service.list_destinations()
    ]


def recommend(
    *,
    session: Session,
    driver_id: UUID,
    start_at: datetime,
    end_at: datetime,
    seats: int,
    estimated_km: int,
    destination_id: UUID | None = None,
) -> Recommendation:
    """US-19. Other modules ask here; they do not import the recommendation service."""
    return service.recommend(
        session=session,
        driver_id=driver_id,
        start_at=start_at,
        end_at=end_at,
        seats=seats,
        estimated_km=estimated_km,
        destination_id=destination_id,
    )


def get_reservation(session: Session, reservation_id: UUID) -> ReservationSummaryDTO | None:
    """Return a reservation summary, or None if it does not exist."""
    reservation = service.find_reservation(session, reservation_id)
    return None if reservation is None else _to_summary(reservation)


def activate_reservation(session: Session, reservation_id: UUID) -> ReservationSummaryDTO:
    """Move a CONFIRMED reservation to ACTIVE at pickup (409 INVALID_RESERVATION_STATE otherwise)."""
    return _to_summary(service.activate_reservation(session, reservation_id))


def complete_reservation(session: Session, reservation_id: UUID) -> ReservationSummaryDTO:
    """Move an ACTIVE reservation to COMPLETED at return (409 INVALID_RESERVATION_STATE otherwise)."""
    return _to_summary(service.complete_reservation(session, reservation_id))


def has_reservation_at(session: Session, vehicle_id: UUID, at: datetime) -> bool:
    """Return True if a non-cancelled reservation for this vehicle covers ``at`` (US-31)."""
    return _has_reservation_at(session, vehicle_id, at)


def list_ride_offers(session: Session, destination_id: UUID) -> list[RideOffer]:
    """Reservations at this destination that allow sharing and still have a free seat."""
    offers: list[RideOffer] = []
    for reservation, destination, passengers in shareable_reservations(session, destination_id):
        vehicle = vehicle_api.get_vehicle(session, reservation.vehicle_id)
        seat_count = vehicle.seat_count if vehicle is not None else reservation.seats_needed
        free = seat_count - reservation.seats_needed - int(passengers or 0)
        if free < 1 or vehicle is None:
            continue
        driver = identity_api.get_user_summary(session, reservation.requester_id)
        offers.append(
            RideOffer(
                reservation_id=reservation.id,
                vehicle=vehicle,
                driver_id=reservation.requester_id,
                driver_name=driver.full_name if driver is not None else "Unknown",
                destination_id=destination.id,
                destination_name=destination.name,
                destination_city=destination.city,
                distance_km_from_base=destination.distance_km_from_base,
                start_at=reservation.start_at,
                end_at=reservation.end_at,
                seats_available=free,
            )
        )
    return offers


def seats_available(session: Session, reservation_id: UUID) -> int:
    """Free seats left for passengers: vehicle seats minus the party already on the trip."""
    reservation = service.find_reservation(session, reservation_id)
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
    reservation = service.find_reservation(session, reservation_id)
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
    if (
        find_user_overlap(
            session,
            user_id,
            reservation.start_at,
            reservation.end_at,
            exclude_reservation_id=reservation.id,
        )
        is not None
    ):
        raise DomainError(
            409, "RESERVATION_CONFLICT", "You already have a reservation or joined ride in this period."
        )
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


__all__ = [
    "ReportReservation",
    "list_reservations_in_period",
    "vehicles_for_trips",
    "JoinedRide",
    "LocationView",
    "PassengerSeat",
    "Recommendation",
    "ReservationSummaryDTO",
    "RideOffer",
    "activate_reservation",
    "complete_reservation",
    "get_reservation",
    "has_reservation_at",
    "join_ride",
    "list_locations",
    "list_ride_offers",
    "recommend",
    "remove_passenger",
    "seats_available",
]


@dataclass(frozen=True, slots=True)
class ReportReservation:
    reservation_id: UUID
    vehicle_id: UUID
    start_at: datetime
    end_at: datetime
    status: str
    estimated_km: int
    passenger_count: int


def list_reservations_in_period(
    session: Session, start_at: datetime, end_at: datetime
) -> list[ReportReservation]:
    """All non-cancelled overlaps with [start_at, end_at), including partial trips."""
    passengers = (
        select(func.count(RidePassengerModel.user_id))
        .where(RidePassengerModel.reservation_id == ReservationModel.id)
        .scalar_subquery()
    )
    r = ReservationModel
    query = select(r.id, r.vehicle_id, r.start_at, r.end_at, r.status, r.estimated_km, passengers).where(
        r.status != "CANCELLED", r.start_at < end_at, r.end_at > start_at
    )
    return [ReportReservation(*row) for row in session.execute(query)]


def vehicles_for_trips(session: Session, ids: list[UUID]) -> dict[UUID, UUID]:
    r = ReservationModel
    return dict(
        session.execute(select(r.id, r.vehicle_id).where(r.id.in_(ids), r.status == "COMPLETED")).all()
    )
