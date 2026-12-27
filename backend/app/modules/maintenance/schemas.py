"""Pydantic request/response models of the maintenance module. They must match docs/openapi.yaml (tags: maintenance)."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.maintenance.domain import AlertLevel, AlertStatus, EvaluationStatus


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


class MaintenanceRuleResponse(BaseModel):
    """openapi.yaml · components.schemas.MaintenanceRule"""

    id: UUID
    code: str
    name: str
    intervalKm: int | None
    intervalMonths: int | None
    warnKm: int | None
    warnDays: int | None
    active: bool


class MaintenanceRuleUpdateRequest(BaseModel):
    """openapi.yaml · components.schemas.MaintenanceRuleUpdate. A field that is not sent keeps its value."""

    intervalKm: int | None = Field(default=None, ge=1, le=1_000_000)
    intervalMonths: int | None = Field(default=None, ge=1, le=1200)
    warnKm: int | None = Field(default=None, ge=0, le=1_000_000)
    warnDays: int | None = Field(default=None, ge=0, le=36_500)
    active: bool = True


class CalendarEntryResponse(BaseModel):
    """openapi.yaml · components.schemas.CalendarEntry"""

    vehicleId: UUID
    plate: str
    ruleCode: str
    expectedDate: date
    expectedKm: int | None
    estimated: bool
    status: EvaluationStatus


class MaintenanceAlertResponse(BaseModel):
    """openapi.yaml · components.schemas.MaintenanceAlert"""

    id: UUID
    vehicleId: UUID
    plate: str
    ruleCode: str
    level: AlertLevel
    status: AlertStatus
    message: str
    odometerKmAtAlert: int | None
    createdAt: datetime
    resolvedAt: datetime | None


class PageMeta(BaseModel):
    """openapi.yaml · components.schemas.PageMeta"""

    page: int
    size: int
    totalElements: int
    totalPages: int


class MaintenanceAlertPage(BaseModel):
    """openapi.yaml · components.schemas.MaintenanceAlertPage"""

    content: list[MaintenanceAlertResponse]
    page: PageMeta


class NewMaintenanceRecordRequest(BaseModel):
    """openapi.yaml · components.schemas.NewMaintenanceRecord"""

    vehicleId: UUID
    ruleCodes: list[str] = Field(min_length=1)
    odometerKm: int = Field(ge=0)
    performedAt: date
    cost: float | None = Field(default=None, ge=0)
    workshop: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)


class UserSummary(BaseModel):
    """openapi.yaml · components.schemas.UserSummary"""

    id: UUID
    fullName: str


class MaintenanceRecordResponse(BaseModel):
    """openapi.yaml · components.schemas.MaintenanceRecord"""

    id: UUID
    vehicleId: UUID
    ruleCodes: list[str]
    odometerKm: int
    performedAt: date
    cost: float | None
    workshop: str | None
    notes: str | None
    recordedBy: UserSummary
    resolvedAlertIds: list[UUID]
    vehicleStatus: str
