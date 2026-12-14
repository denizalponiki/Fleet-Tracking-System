"""Pydantic request/response models of the vehicle module. They must match docs/openapi.yaml (tags: vehicles)."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.modules.vehicle.domain import FuelType, LicenseClass, VehicleStatus, VehicleType

PLATE_PATTERN = r"^(0[1-9]|[1-7][0-9]|8[01]) [A-Z]{1,3} [0-9]{2,4}$"
MAX_INT = 2_147_483_647  # largest value of the odometer_km column


class NewVehicleRequest(BaseModel):
    """openapi.yaml · components.schemas.NewVehicle"""

    plate: str = Field(pattern=PLATE_PATTERN)
    brandModel: str | None = Field(default=None, max_length=80)
    type: VehicleType
    seatCount: int = Field(ge=1, le=60)
    fuelType: FuelType
    tankCapacityLiters: float = Field(gt=0, le=300)
    requiredLicenseClass: LicenseClass
    odometerKm: int = Field(ge=0, le=MAX_INT)
    modelYear: int | None = Field(default=None, ge=1990, le=2030)

    @field_validator("tankCapacityLiters")
    @classmethod
    def _not_zero_after_rounding(cls, value: float) -> float:
        rounded = round(value, 2)  # the column keeps two decimals
        if rounded == 0:
            raise ValueError("Must be at least 0.01.")
        return rounded

    @property
    def tank_capacity(self) -> Decimal:
        return Decimal(str(self.tankCapacityLiters))


class MaintenanceSummaryResponse(BaseModel):
    """openapi.yaml · components.schemas.MaintenanceSummary"""

    overallStatus: Literal["OK", "DUE_SOON", "DUE"]
    nextRuleCode: str | None = None
    remainingKm: int | None = None
    remainingDays: int | None = None


class VehicleResponse(BaseModel):
    """openapi.yaml · components.schemas.Vehicle"""

    id: UUID
    plate: str
    brandModel: str | None = None
    type: VehicleType
    seatCount: int
    fuelType: FuelType
    tankCapacityLiters: float
    requiredLicenseClass: LicenseClass
    odometerKm: int
    modelYear: int | None = None
    status: VehicleStatus
    maintenance: MaintenanceSummaryResponse


class PageMeta(BaseModel):
    """openapi.yaml · components.schemas.PageMeta"""

    page: int
    size: int
    totalElements: int
    totalPages: int


class VehiclePageResponse(BaseModel):
    """openapi.yaml · components.schemas.VehiclePage"""

    content: list[VehicleResponse]
    page: PageMeta
