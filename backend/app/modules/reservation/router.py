"""HTTP routes of the reservation module (OpenAPI tags: reservations, locations).

Each route uses the operationId from docs/openapi.yaml and is guarded with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.modules.reservation.api import list_locations as list_location_views
from app.modules.reservation.api import recommend
from app.modules.reservation.domain import ClassifiedVehicle
from app.modules.reservation.schemas import (
    BlockedVehicleResponse,
    Location,
    ReasonResponse,
    RecommendationQueryResponse,
    RecommendationResultResponse,
    VehicleOptionResponse,
    VehicleSummaryResponse,
)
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
