"""HTTP routes of the vehicle module (OpenAPI tags: vehicles).

Add one route per operation in docs/openapi.yaml with the same operationId, and guard it with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.modules.vehicle import service
from app.modules.vehicle.domain import MaintenanceSummary, NewVehicle, Vehicle
from app.modules.vehicle.schemas import MaintenanceSummaryResponse, NewVehicleRequest, VehicleResponse
from app.shared.db import get_session
from app.shared.security import CurrentUser, Role, require_role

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
