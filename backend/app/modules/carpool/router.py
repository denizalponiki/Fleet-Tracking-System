"""HTTP routes of the carpool module (OpenAPI tags: carpool)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.modules.carpool.schemas import (
    LocationResponse,
    PassengerResponse,
    ReservationResponse,
    RideMatchResponse,
    UserSummaryResponse,
    VehicleSummaryResponse,
)
from app.modules.carpool.service import find_matches
from app.modules.reservation import api as reservation_api
from app.modules.reservation.api import JoinedRide
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["carpool"])


def _to_response(ride: JoinedRide) -> ReservationResponse:
    return ReservationResponse(
        id=ride.id,
        vehicle=VehicleSummaryResponse(
            id=ride.vehicle.id,
            plate=ride.vehicle.plate,
            type=ride.vehicle.type,
            seatCount=ride.vehicle.seat_count,
            odometerKm=ride.vehicle.odometer_km,
            status=ride.vehicle.status,
        ),
        requester=UserSummaryResponse(id=ride.requester_id, fullName=ride.requester_name),
        destination=LocationResponse(
            id=ride.destination_id,
            name=ride.destination_name,
            city=ride.destination_city,
            distanceKmFromBase=ride.distance_km_from_base,
        ),
        purpose=ride.purpose,
        startAt=ride.start_at,
        endAt=ride.end_at,
        estimatedKm=ride.estimated_km,
        seatsNeeded=ride.seats_needed,
        seatsAvailable=ride.seats_available,
        allowRideSharing=ride.allow_ride_sharing,
        status=ride.status,
        passengers=[
            PassengerResponse(userId=seat.user_id, fullName=seat.full_name, joinedAt=seat.joined_at)
            for seat in ride.passengers
        ],
        createdAt=ride.created_at,
    )


@router.get("/rides/matches", operation_id="findRideMatches", response_model=list[RideMatchResponse])
def find_ride_matches(
    destinationId: UUID,
    departAt: datetime,
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
    seats: Annotated[int, Query(ge=1)] = 1,
    toleranceMinutes: Annotated[int, Query(ge=0, le=240)] = 30,
) -> list[RideMatchResponse]:
    del user
    matches = find_matches(
        session,
        destination_id=destinationId,
        depart_at=departAt,
        seats=seats,
        tolerance_minutes=toleranceMinutes,
    )
    return [
        RideMatchResponse(
            reservationId=item.offer.reservation_id,
            vehicle=VehicleSummaryResponse(
                id=item.offer.vehicle.id,
                plate=item.offer.vehicle.plate,
                type=item.offer.vehicle.type,
                seatCount=item.offer.vehicle.seat_count,
                odometerKm=item.offer.vehicle.odometer_km,
                status=item.offer.vehicle.status,
            ),
            driver=UserSummaryResponse(id=item.offer.driver_id, fullName=item.offer.driver_name),
            destination=LocationResponse(
                id=item.offer.destination_id,
                name=item.offer.destination_name,
                city=item.offer.destination_city,
                distanceKmFromBase=item.offer.distance_km_from_base,
            ),
            startAt=item.offer.start_at,
            endAt=item.offer.end_at,
            seatsAvailable=item.offer.seats_available,
            departureDiffMinutes=item.departure_diff_minutes,
        )
        for item in matches
    ]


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


@router.delete(
    "/reservations/{reservationId}/passengers/{userId}",
    operation_id="leaveRide",
    status_code=204,
)
def leave_ride(
    reservationId: UUID,
    userId: UUID,
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    reservation_api.remove_passenger(
        session,
        reservation_id=reservationId,
        passenger_id=userId,
        actor_id=user.id,
        actor_role=user.role,
    )
    return Response(status_code=204)
