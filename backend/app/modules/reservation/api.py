"""Public facade of the reservation module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.reservation.repository import shareable_reservations
from app.modules.reservation.service import list_destinations
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO


@dataclass(frozen=True, slots=True)
class LocationView:
    id: UUID
    name: str
    city: str
    distance_km_from_base: int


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
