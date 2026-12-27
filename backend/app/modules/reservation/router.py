"""HTTP routes of the reservation module (OpenAPI tags: reservations, locations).

Each route uses the operationId from docs/openapi.yaml and is guarded with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

import math
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Response
from sqlalchemy.orm import Session

from app.modules.reservation.api import list_locations as list_location_views
from app.modules.reservation.api import recommend
from app.modules.reservation.domain import ClassifiedVehicle
from app.modules.reservation.schemas import (
    BlockedVehicleResponse,
    CancelRequest,
    Location,
    LocationResponse,
    NewReservationRequest,
    PageMetaResponse,
    PassengerResponse,
    ReasonResponse,
    RecommendationQueryResponse,
    RecommendationResultResponse,
    ReservationPageResponse,
    ReservationResponse,
    ReservationStatus,
    UserSummaryResponse,
    VehicleOptionResponse,
    VehicleSummaryResponse,
)
from app.modules.reservation.service import (
    CreatedReservation,
    ReservationView,
    cancel_reservation,
    create_reservation,
    list_reservations,
    open_reservation,
)
from app.shared.config import get_settings
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["reservations", "locations"])


def _summary(item: ClassifiedVehicle) -> VehicleSummaryResponse:
    vehicle = item.vehicle
    return VehicleSummaryResponse(
        id=vehicle.id,
        plate=vehicle.plate,
        type=vehicle.type,
        seatCount=vehicle.seat_count,
        odometerKm=vehicle.odometer_km,
        status=vehicle.status,
    )


def _reasons(reasons: tuple) -> list[ReasonResponse]:
    return [ReasonResponse(code=reason.code, message=reason.message) for reason in reasons]


def _created_to_response(created: CreatedReservation) -> ReservationResponse:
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
        cancelReason=reservation.cancel_reason,
    )


def _view_to_response(view: ReservationView) -> ReservationResponse:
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
        cancelReason=reservation.cancel_reason,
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


@router.get(
    "/vehicles/recommendations",
    operation_id="getVehicleRecommendations",
    summary="Recommend suitable vehicles for a trip and list unsuitable ones with reasons",
    response_model=RecommendationResultResponse,
)
def get_vehicle_recommendations(
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
    startAt: datetime,
    endAt: datetime,
    seats: Annotated[int, Query(ge=1, le=60)],
    estimatedKm: Annotated[int, Query(ge=1, le=5000)],
    destinationId: UUID | None = None,
) -> RecommendationResultResponse:
    result = recommend(
        driver_id=user.id,
        start_at=startAt,
        end_at=endAt,
        seats=seats,
        estimated_km=estimatedKm,
        destination_id=destinationId,
        session=session,
    )
    return RecommendationResultResponse(
        query=RecommendationQueryResponse(
            startAt=result.start_at,
            endAt=result.end_at,
            seats=result.seats,
            estimatedKm=result.estimated_km,
            destinationId=result.destination_id,
        ),
        recommended=[
            VehicleOptionResponse(vehicle=_summary(item), score=item.score, warnings=_reasons(item.warnings))
            for item in result.recommended
        ],
        blocked=[
            BlockedVehicleResponse(vehicle=_summary(item), reasons=_reasons(item.reasons))
            for item in result.blocked
        ],
    )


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
        content=[_view_to_response(row) for row in rows],
        page=PageMetaResponse(page=page, size=size, totalElements=total, totalPages=pages),
    )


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
    return _created_to_response(created)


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
    return _view_to_response(view)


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
    return _view_to_response(cancelled)
