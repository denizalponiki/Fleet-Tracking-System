"""HTTP routes of the vehicle module (OpenAPI tags: vehicles).

Add one route per operation in docs/openapi.yaml with the same operationId, and guard it with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

import math
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.modules.vehicle import service
from app.modules.vehicle.domain import MaintenanceSummary, NewVehicle, Vehicle, VehicleStatus, VehicleType
from app.modules.vehicle.schemas import (
    MaintenanceSummaryResponse,
    NewVehicleRequest,
    PageMeta,
    VehiclePageResponse,
    VehicleResponse,
    VehicleStatusChangeRequest,
    VehicleUpdateRequest,
)
from app.shared.db import get_session
from app.shared.security import CurrentUser, Role, current_user, require_role

router = APIRouter(tags=["vehicles"])


def _vehicle_response(vehicle: Vehicle, maintenance: MaintenanceSummary) -> VehicleResponse:
    return VehicleResponse(
        id=vehicle.id,
        plate=vehicle.plate,
        brandModel=vehicle.brand_model,
        type=vehicle.vehicle_type,
        seatCount=vehicle.seat_count,
        fuelType=vehicle.fuel_type,
        tankCapacityLiters=float(vehicle.tank_capacity_liters),
        requiredLicenseClass=vehicle.required_license_class,
        odometerKm=vehicle.odometer_km,
        modelYear=vehicle.model_year,
        status=vehicle.status,
        maintenance=MaintenanceSummaryResponse(
            overallStatus=maintenance.overall_status,
            nextRuleCode=maintenance.next_rule_code,
            remainingKm=maintenance.remaining_km,
            remainingDays=maintenance.remaining_days,
        ),
    )


@router.get(
    "/vehicles",
    operation_id="listVehicles",
    response_model=VehiclePageResponse,
    response_model_exclude_none=True,
    summary="List vehicles with the data shown on vehicle status cards",
)
def list_vehicles(
    _user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
    vehicle_status: Annotated[VehicleStatus | None, Query(alias="status")] = None,
    vehicle_type: Annotated[VehicleType | None, Query(alias="type")] = None,
    min_seats: Annotated[int | None, Query(alias="minSeats", ge=1)] = None,
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> VehiclePageResponse:
    vehicles, total = service.list_vehicles(session, vehicle_status, vehicle_type, min_seats, page, size)
    return VehiclePageResponse(
        content=[_vehicle_response(vehicle, maintenance) for vehicle, maintenance in vehicles],
        page=PageMeta(page=page, size=size, totalElements=total, totalPages=math.ceil(total / size)),
    )


@router.post(
    "/vehicles",
    operation_id="createVehicle",
    status_code=status.HTTP_201_CREATED,
    response_model=VehicleResponse,
    response_model_exclude_none=True,
    summary="Add a vehicle to the fleet",
)
def create_vehicle(
    body: NewVehicleRequest,
    _manager: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER))],
    session: Annotated[Session, Depends(get_session)],
) -> VehicleResponse:
    vehicle, maintenance = service.add_vehicle(
        session,
        NewVehicle(
            plate=body.plate,
            brand_model=body.brandModel,
            vehicle_type=body.type,
            seat_count=body.seatCount,
            fuel_type=body.fuelType,
            tank_capacity_liters=body.tank_capacity,
            required_license_class=body.requiredLicenseClass,
            odometer_km=body.odometerKm,
            model_year=body.modelYear,
        ),
    )
    return _vehicle_response(vehicle, maintenance)


@router.get(
    "/vehicles/{vehicleId}",
    operation_id="getVehicle",
    response_model=VehicleResponse,
    response_model_exclude_none=True,
    summary="Return vehicle details",
)
def get_vehicle(
    vehicleId: UUID,
    _user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> VehicleResponse:
    return _vehicle_response(*service.get_vehicle_details(session, vehicleId))


@router.patch(
    "/vehicles/{vehicleId}",
    operation_id="updateVehicle",
    response_model=VehicleResponse,
    response_model_exclude_none=True,
    summary="Update vehicle details",
)
def update_vehicle(
    vehicleId: UUID,
    body: VehicleUpdateRequest,
    _manager: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER))],
    session: Annotated[Session, Depends(get_session)],
) -> VehicleResponse:
    """US-09 · T-09.1 (#190)."""
    return _vehicle_response(*service.update_details(session, vehicleId, body.changes()))


@router.post(
    "/vehicles/{vehicleId}/status",
    operation_id="changeVehicleStatus",
    response_model=VehicleResponse,
    response_model_exclude_none=True,
    summary="Change a vehicle's status manually",
)
def change_vehicle_status(
    vehicleId: UUID,
    body: VehicleStatusChangeRequest,
    user: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER, Role.MAINTENANCE_OFFICER))],
    session: Annotated[Session, Depends(get_session)],
) -> VehicleResponse:
    """US-09 · T-09.1 (#190)."""
    return _vehicle_response(
        *service.change_status_manually(session, vehicleId, body.status, body.reason, user.id)
    )
