"""Pydantic request/response models of the fuel module. They must match docs/openapi.yaml (tags: fuel)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field


class NewFuelReceipt(BaseModel):
    """openapi.yaml · components.schemas.NewFuelReceipt"""

    vehicleId: UUID
    reservationId: UUID | None = None
    liters: float = Field(gt=0)
    totalPrice: float = Field(gt=0, description="TRY")
    odometerKm: int = Field(ge=0)
    fullTank: bool
    station: str | None = Field(default=None, max_length=120)
    filledAt: AwareDatetime


class UserSummary(BaseModel):
    id: UUID
    fullName: str


FuelAnomalyType = Literal["CONSUMPTION_SPIKE", "OUTSIDE_RESERVATION"]


class FuelAnomaly(BaseModel):
    """openapi.yaml · components.schemas.FuelAnomaly"""

    receiptId: UUID
    vehicleId: UUID
    plate: str
    type: FuelAnomalyType
    measuredLPer100Km: float | None = None
    baselineLPer100Km: float | None = None
    deviationPercent: float | None = None
    detectedAt: datetime


class FuelReceipt(BaseModel):
    """openapi.yaml · components.schemas.FuelReceipt"""

    id: UUID
    vehicleId: UUID
    reservationId: UUID | None
    liters: float
    totalPrice: float
    unitPrice: float = Field(description="TRY per litre")
    odometerKm: int
    fullTank: bool
    station: str | None
    filledAt: datetime
    recordedBy: UserSummary
    anomaly: FuelAnomaly | None = None


class ConsumptionSegment(BaseModel):
    fromKm: int
    toKm: int
    liters: float
    lPer100Km: float
    anomalous: bool


class ConsumptionSummary(BaseModel):
    """openapi.yaml · components.schemas.ConsumptionSummary"""

    vehicleId: UUID
    from_: date | None = Field(default=None, alias="from", serialization_alias="from")
    to: date | None = None
    totalLiters: float
    totalKm: int
    averageLPer100Km: float | None
    baselineLPer100Km: float | None
    segments: list[ConsumptionSegment]

    model_config = {"populate_by_name": True}


ExpenseCategory = Literal["TOLL", "PARKING", "CAR_WASH", "BRIDGE", "OTHER"]


class NewExpense(BaseModel):
    """openapi.yaml · components.schemas.NewExpense"""

    vehicleId: UUID
    reservationId: UUID | None = None
    category: ExpenseCategory
    amount: float = Field(ge=0.01, le=9_999_999.99, description="TRY")
    spentAt: AwareDatetime
    description: str | None = Field(default=None, max_length=300)


class Expense(BaseModel):
    """openapi.yaml · components.schemas.Expense"""

    id: UUID
    vehicleId: UUID
    reservationId: UUID | None = None
    category: ExpenseCategory
    amount: float
    spentAt: datetime
    description: str | None = None
    recordedBy: UserSummary
