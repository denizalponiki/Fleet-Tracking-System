"""HTTP routes of the maintenance module (OpenAPI tags: maintenance).

Add one route per operation in docs/openapi.yaml with the same operationId, and guard it with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.modules.maintenance import service
from app.modules.maintenance.schemas import RuleEvaluationResponse, VehicleMaintenanceStatusResponse
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["maintenance"])


@router.get(
    "/vehicles/{vehicleId}/maintenance-status",
    operation_id="getMaintenanceStatus",
    response_model=VehicleMaintenanceStatusResponse,
    summary="Return remaining km / days and status for every maintenance rule of a vehicle",
)
def get_maintenance_status(
    vehicleId: UUID,
    _user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> VehicleMaintenanceStatusResponse:
    result = service.get_maintenance_status(session, vehicleId, datetime.now(UTC))
    return VehicleMaintenanceStatusResponse(
        vehicleId=result.vehicle_id,
        plate=result.plate,
        odometerKm=result.odometer_km,
        overallStatus=result.overall_status,
        evaluations=[
            RuleEvaluationResponse(
                ruleCode=item.rule_code,
                ruleName=item.rule_name,
                lastServiceKm=item.last_service_km,
                lastServiceDate=item.last_service_date,
                nextDueKm=item.next_due_km,
                nextDueDate=item.next_due_date,
                remainingKm=item.remaining_km,
                remainingDays=item.remaining_days,
                status=item.status,
            )
            for item in result.evaluations
        ],
    )
