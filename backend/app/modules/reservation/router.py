"""HTTP routes of the reservation module (OpenAPI tags: reservations, locations).

Each route uses the operationId from docs/openapi.yaml and is guarded with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.modules.reservation.api import list_locations as list_location_views
from app.modules.reservation.schemas import (
    Location,
    LocationResponse,
    NewReservationRequest,
    ReservationResponse,
    UserSummaryResponse,
    VehicleSummaryResponse,
)
from app.modules.reservation.service import CreatedReservation, create_reservation
from app.shared.config import get_settings
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["reservations", "locations"])


def _to_response(created: CreatedReservation) -> ReservationResponse:
    reservation = created.reservation
    return ReservationResponse(
        id=reservation.id,
        vehicle=VehicleSummaryResponse(
            id=reservation.vehicle_id,
            plate=created.plate,
            type=created.vehicle_type,
            seatCount=created.seat_count,
            odometerKm=created.odometer_km,
            status=created.vehicle_status,
        ),
        requester=UserSummaryResponse(id=reservation.requester_id, fullName=created.requester_name),
        destination=LocationResponse(
            id=reservation.destination_id,
            name=created.destination_name,
            city=created.destination_city,
            distanceKmFromBase=created.distance_km_from_base,
        ),
        purpose=reservation.purpose,
        startAt=reservation.start_at,
        endAt=reservation.end_at,
        estimatedKm=reservation.estimated_km,
        seatsNeeded=reservation.seats_needed,
        seatsAvailable=created.seat_count - reservation.seats_needed,
        allowRideSharing=reservation.allow_ride_sharing,
        status=reservation.status,
        passengers=[],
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
    "/reservations",
    operation_id="createReservation",
    status_code=201,
    summary="Reserve a vehicle for a trip",
    response_model=ReservationResponse,
)
def post_reservation(
    body: NewReservationRequest,
    response: Response,
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ReservationResponse:
    created = create_reservation(
        session,
        requester_id=user.id,
        vehicle_id=body.vehicle_id,
        destination_id=body.destination_id,
        purpose=body.purpose,
        start_at=body.start_at,
        end_at=body.end_at,
        estimated_km=body.estimated_km,
        seats_needed=body.seats_needed,
        allow_ride_sharing=body.allow_ride_sharing,
    )
    response.headers["Location"] = f"{get_settings().api_prefix}/reservations/{created.reservation.id}"
    return _to_response(created)
