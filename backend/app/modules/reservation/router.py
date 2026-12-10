"""HTTP routes of the reservation module (OpenAPI tags: reservations, locations)."""

import math
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.modules.reservation.api import list_locations as list_location_views
from app.modules.reservation.schemas import (
    Location,
    LocationResponse,
    PageMetaResponse,
    PassengerResponse,
    ReservationPageResponse,
    ReservationResponse,
    ReservationStatus,
    UserSummaryResponse,
    VehicleSummaryResponse,
)
from app.modules.reservation.service import ReservationView, list_reservations, open_reservation
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["reservations", "locations"])


def _to_response(view: ReservationView) -> ReservationResponse:
    reservation = view.reservation
    taken = reservation.seats_needed + len(view.passengers)
    return ReservationResponse(
        id=reservation.id,
        vehicle=VehicleSummaryResponse(
            id=view.vehicle.id,
            plate=view.vehicle.plate,
            type=view.vehicle.type,
            seatCount=view.vehicle.seat_count,
            odometerKm=view.vehicle.odometer_km,
            status=view.vehicle.status,
        ),
        requester=UserSummaryResponse(id=reservation.requester_id, fullName=view.requester_name),
        destination=LocationResponse(
            id=reservation.destination_id,
            name=view.destination_name,
            city=view.destination_city,
            distanceKmFromBase=view.distance_km_from_base,
        ),
        purpose=reservation.purpose,
        startAt=reservation.start_at,
        endAt=reservation.end_at,
        estimatedKm=reservation.estimated_km,
        seatsNeeded=reservation.seats_needed,
        seatsAvailable=max(view.vehicle.seat_count - taken, 0),
        allowRideSharing=reservation.allow_ride_sharing,
        status=reservation.status,
        passengers=[
            PassengerResponse(userId=item.user_id, fullName=item.full_name, joinedAt=item.joined_at)
            for item in view.passengers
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


@router.get("/reservations", operation_id="listReservations", response_model=ReservationPageResponse)
def get_reservations(
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
    status: ReservationStatus | None = None,
    vehicleId: UUID | None = None,
    start_from: Annotated[datetime | None, Query(alias="from")] = None,
    end_to: Annotated[datetime | None, Query(alias="to")] = None,
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ReservationPageResponse:
    rows, total = list_reservations(
        session,
        user_id=user.id,
        role=user.role,
        status=status.value if status is not None else None,
        vehicle_id=vehicleId,
        start_from=start_from,
        end_to=end_to,
        page=page,
        size=size,
    )
    pages = math.ceil(total / size) if total else 0
    return ReservationPageResponse(
        content=[_to_response(row) for row in rows],
        page=PageMetaResponse(page=page, size=size, totalElements=total, totalPages=pages),
    )


@router.get(
    "/reservations/{reservationId}",
    operation_id="getReservation",
    response_model=ReservationResponse,
)
def get_reservation_by_id(
    reservationId: UUID,
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ReservationResponse:
    view = open_reservation(session, reservation_id=reservationId, user_id=user.id, role=user.role)
    return _to_response(view)
