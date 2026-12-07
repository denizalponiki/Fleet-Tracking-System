"""HTTP routes of the carpool module (OpenAPI tags: carpool)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.modules.carpool.schemas import (
    LocationResponse,
    PassengerResponse,
    ReservationResponse,
    UserSummaryResponse,
    VehicleSummaryResponse,
)
from app.modules.reservation import api as reservation_api
from app.modules.reservation.api import JoinedRide
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["carpool"])


def _to_response(ride: JoinedRide) -> ReservationResponse:
    reservation = ride.reservation
    return ReservationResponse(
        id=reservation.id,
        vehicle=VehicleSummaryResponse(
            id=ride.vehicle.id,
            plate=ride.vehicle.plate,
            type=ride.vehicle.type,
            seatCount=ride.vehicle.seat_count,
            odometerKm=ride.vehicle.odometer_km,
            status=ride.vehicle.status,
        ),
        requester=UserSummaryResponse(id=reservation.requester_id, fullName=ride.requester_name),
        destination=LocationResponse(
            id=reservation.destination_id,
            name=ride.destination_name,
            city=ride.destination_city,
            distanceKmFromBase=ride.distance_km_from_base,
        ),
        purpose=reservation.purpose,
        startAt=reservation.start_at,
        endAt=reservation.end_at,
        estimatedKm=reservation.estimated_km,
        seatsNeeded=reservation.seats_needed,
        seatsAvailable=ride.seats_available,
        allowRideSharing=reservation.allow_ride_sharing,
        status=reservation.status,
        passengers=[
            PassengerResponse(userId=seat.user_id, fullName=seat.full_name, joinedAt=seat.joined_at)
            for seat in ride.passengers
        ],
        createdAt=reservation.created_at,
    )


@router.post(
    "/reservations/{reservationId}/passengers",
    operation_id="joinRide",
    response_model=ReservationResponse,
    status_code=201,
)
def join_ride(
    reservationId: UUID,
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ReservationResponse:
    return _to_response(reservation_api.join_ride(session, reservationId, user.id))
