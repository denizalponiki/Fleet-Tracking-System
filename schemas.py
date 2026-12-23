"""Pydantic request/response models of the handover module. They must match docs/openapi.yaml (tags: handover)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.handover.domain import HandoverType


class ChecklistTemplateItemResponse(BaseModel):
    code: str
    label: str
    required: bool


class ChecklistTemplateResponse(BaseModel):
    type: HandoverType
    items: list[ChecklistTemplateItemResponse]


class ChecklistItemResultRequest(BaseModel):
    code: str = Field(min_length=1)
    ok: bool
    note: str | None = Field(default=None, max_length=300)


class PickupRequest(BaseModel):
    """Body of POST /reservations/{reservationId}/pickup. Out-of-range numbers give 400 VALIDATION_ERROR."""

    model_config = ConfigDict(populate_by_name=True)

    odometer_km: int = Field(alias="odometerKm", ge=0)
    fuel_level_percent: int = Field(alias="fuelLevelPercent", ge=0, le=100)
    items: list[ChecklistItemResultRequest]
    notes: str | None = Field(default=None, max_length=500)


class ChecklistItemResultResponse(BaseModel):
    code: str
    ok: bool
    note: str | None = None


class UserSummaryResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    full_name: str = Field(alias="fullName")


class HandoverRecordResponse(BaseModel):
    """HandoverRecord in docs/openapi.yaml."""

    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    reservation_id: UUID = Field(alias="reservationId")
    type: HandoverType
    odometer_km: int = Field(alias="odometerKm")
    fuel_level_percent: int = Field(alias="fuelLevelPercent")
    items: list[ChecklistItemResultResponse]
    notes: str | None = None
    recorded_by: UserSummaryResponse = Field(alias="recordedBy")
    recorded_at: datetime = Field(alias="recordedAt")


DamageArea = Literal["FRONT", "REAR", "LEFT", "RIGHT", "ROOF", "INTERIOR", "WINDSHIELD", "TIRES", "OTHER"]
DamageSeverity = Literal["MINOR", "MODERATE", "SEVERE"]


class NewDamageRequest(BaseModel):
    """NewDamage in docs/openapi.yaml."""

    model_config = ConfigDict(populate_by_name=True)

    area: DamageArea
    severity: DamageSeverity
    description: str = Field(min_length=3, max_length=500)
    # http(s) only: the web application shows this value as a link.
    photo_url: str | None = Field(default=None, alias="photoUrl", max_length=2000, pattern=r"^https?://\S+$")


class NewDamageReportRequest(NewDamageRequest):
    """NewDamageReport in docs/openapi.yaml: body of POST /damage-reports."""

    vehicle_id: UUID = Field(alias="vehicleId")
    reservation_id: UUID | None = Field(default=None, alias="reservationId")


class ReturnRequest(BaseModel):
    """Body of POST /reservations/{reservationId}/return. Out-of-range numbers give 400 VALIDATION_ERROR."""

    model_config = ConfigDict(populate_by_name=True)

    odometer_km: int = Field(alias="odometerKm", ge=0)
    fuel_level_percent: int = Field(alias="fuelLevelPercent", ge=0, le=100)
    items: list[ChecklistItemResultRequest]
    damages: list[NewDamageRequest] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=500)


class MaintenanceAlertResponse(BaseModel):
    """MaintenanceAlert in docs/openapi.yaml."""

    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    vehicle_id: UUID = Field(alias="vehicleId")
    plate: str
    rule_code: str = Field(alias="ruleCode")
    level: str
    status: str
    message: str
    odometer_km_at_alert: int | None = Field(default=None, alias="odometerKmAtAlert")
    created_at: datetime = Field(alias="createdAt")
    resolved_at: datetime | None = Field(default=None, alias="resolvedAt")


class ReturnResultResponse(BaseModel):
    """ReturnResult in docs/openapi.yaml."""

    model_config = ConfigDict(populate_by_name=True)

    handover: HandoverRecordResponse
    trip_km: int = Field(alias="tripKm")
    km_limit_exceeded: bool = Field(alias="kmLimitExceeded")
    vehicle_status: str = Field(alias="vehicleStatus")
    maintenance_alerts: list[MaintenanceAlertResponse] = Field(alias="maintenanceAlerts")


class DamageReportResponse(BaseModel):
    """DamageReport in docs/openapi.yaml."""

    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    vehicle_id: UUID = Field(alias="vehicleId")
    reservation_id: UUID | None = Field(default=None, alias="reservationId")
    area: str
    severity: str
    description: str
    photo_url: str | None = Field(default=None, alias="photoUrl")
    reported_by: UserSummaryResponse = Field(alias="reportedBy")
    reported_at: datetime = Field(alias="reportedAt")
