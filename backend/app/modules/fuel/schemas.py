"""Pydantic request/response models of the fuel module. They must match docs/openapi.yaml (tags: fuel)."""

from datetime import datetime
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
    anomaly: None = None  # FuelAnomaly is added with US-31
