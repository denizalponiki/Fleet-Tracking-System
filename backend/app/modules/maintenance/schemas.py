"""Pydantic request/response models of the maintenance module. They must match docs/openapi.yaml (tags: maintenance)."""

from datetime import date
from uuid import UUID

from pydantic import BaseModel

from app.modules.maintenance.domain import EvaluationStatus


class RuleEvaluationResponse(BaseModel):
    """openapi.yaml · components.schemas.RuleEvaluation"""

    ruleCode: str
    ruleName: str
    lastServiceKm: int | None
    lastServiceDate: date | None
    nextDueKm: int | None
    nextDueDate: date | None
    remainingKm: int | None
    remainingDays: int | None
    status: EvaluationStatus


class VehicleMaintenanceStatusResponse(BaseModel):
    """openapi.yaml · components.schemas.VehicleMaintenanceStatus"""

    vehicleId: UUID
    plate: str
    odometerKm: int
    overallStatus: EvaluationStatus
    evaluations: list[RuleEvaluationResponse]
