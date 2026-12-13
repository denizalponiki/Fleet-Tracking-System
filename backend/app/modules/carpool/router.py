"""HTTP routes of the carpool module (OpenAPI tags: carpool)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.modules.carpool.schemas import (
    LocationResponse,
    RideMatchResponse,
    UserSummaryResponse,
    VehicleSummaryResponse,
)
from app.modules.carpool.service import find_matches
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["carpool"])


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
