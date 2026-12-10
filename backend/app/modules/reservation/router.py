"""HTTP routes of the reservation module (OpenAPI tags: reservations, locations)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.modules.reservation.api import list_locations as list_location_views
from app.modules.reservation.schemas import (
    CancelRequest,
    Location,
    LocationResponse,
    PassengerResponse,
    ReservationResponse,
    UserSummaryResponse,
    VehicleSummaryResponse,
)
from app.modules.reservation.service import CancelledReservation, cancel_reservation
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["reservations", "locations"])


def _to_response(cancelled: CancelledReservation) -> ReservationResponse:
    reservation = cancelled.reservation
    taken = reservation.seats_needed + len(cancelled.passengers)
    return ReservationResponse(
        id=reservation.id,
        vehicle=VehicleSummaryResponse(
            id=cancelled.vehicle.id,
            plate=cancelled.vehicle.plate,
            type=cancelled.vehicle.type,
            seatCount=cancelled.vehicle.seat_count,
            odometerKm=cancelled.vehicle.odometer_km,
            status=cancelled.vehicle.status,
        ),
        requester=UserSummaryResponse(id=reservation.requester_id, fullName=cancelled.requester_name),
        destination=LocationResponse(
            id=reservation.destination_id,
            name=cancelled.destination_name,
            city=cancelled.destination_city,
            distanceKmFromBase=cancelled.distance_km_from_base,
        ),
        purpose=reservation.purpose,
        startAt=reservation.start_at,
        endAt=reservation.end_at,
        estimatedKm=reservation.estimated_km,
        seatsNeeded=reservation.seats_needed,
        seatsAvailable=max(cancelled.vehicle.seat_count - taken, 0),
        allowRideSharing=reservation.allow_ride_sharing,
        status=reservation.status,
        passengers=[
            PassengerResponse(userId=item.user_id, fullName=item.full_name, joinedAt=item.joined_at)
            for item in cancelled.passengers
        ],
        createdAt=reservation.created_at,
    )


@router.get(
    "/locations",
    operation_id="listLocations",
    summary="List trip destinations and their distance from the main campus",
    response_model=list[Location],
)
def list_locations(_user: Annotated[CurrentUser, Depends(current_user)]) -> list[Location]:
    return [
        Location(
            id=item.id,
            name=item.name,
            city=item.city,
            distanceKmFromBase=item.distance_km_from_base,
        )
        for item in list_location_views()
    ]


@router.post(
    "/reservations/{reservationId}/cancel",
    operation_id="cancelReservation",
    response_model=ReservationResponse,
)
def post_cancel(
    reservationId: UUID,
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
    body: Annotated[CancelRequest | None, Body()] = None,
) -> ReservationResponse:
    cancelled = cancel_reservation(
        session,
        reservation_id=reservationId,
        user_id=user.id,
        role=user.role,
        reason=body.reason if body is not None else None,
    )
    return _to_response(cancelled)
