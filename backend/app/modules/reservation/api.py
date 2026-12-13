"""Public facade of the reservation module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.reservation import service
from app.modules.reservation.models import ReservationModel
from app.modules.reservation.repository import shareable_reservations
from app.modules.reservation.service import Recommendation
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO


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


def _to_summary(reservation: ReservationModel) -> ReservationSummaryDTO:
    return ReservationSummaryDTO(
        id=reservation.id,
        vehicle_id=reservation.vehicle_id,
        requester_id=reservation.requester_id,
        status=reservation.status,
        estimated_km=reservation.estimated_km,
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


__all__ = [
    "LocationView",
    "Recommendation",
    "ReservationSummaryDTO",
    "RideOffer",
    "activate_reservation",
    "complete_reservation",
    "get_reservation",
    "list_locations",
    "list_ride_offers",
    "recommend",
]
