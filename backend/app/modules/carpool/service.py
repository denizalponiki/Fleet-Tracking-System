"""Use cases of the carpool module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.carpool.domain import departure_diff_minutes, is_within_tolerance
from app.modules.reservation import api as reservation_api
from app.modules.reservation.api import RideOffer


@dataclass(frozen=True, slots=True)
class RideMatch:
    offer: RideOffer
    departure_diff_minutes: int


def find_matches(
    session: Session,
    *,
    destination_id: UUID,
    depart_at: datetime,
    seats: int,
    tolerance_minutes: int,
) -> list[RideMatch]:
    matches: list[RideMatch] = []
    for offer in reservation_api.list_ride_offers(session, destination_id):
        diff = departure_diff_minutes(offer.start_at, depart_at)
        if is_within_tolerance(diff, tolerance_minutes, offer.seats_available, seats):
            matches.append(RideMatch(offer=offer, departure_diff_minutes=diff))
    matches.sort(key=lambda item: (item.departure_diff_minutes, item.offer.start_at))
    return matches
