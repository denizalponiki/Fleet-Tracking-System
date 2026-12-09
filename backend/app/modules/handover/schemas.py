"""Pydantic request/response models of the handover module. They must match docs/openapi.yaml (tags: handover)."""

from datetime import datetime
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
