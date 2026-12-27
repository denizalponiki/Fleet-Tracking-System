"""Pydantic request/response models of the vehicle module. They must match docs/openapi.yaml (tags: vehicles)."""

from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field

from app.modules.vehicle.domain import FuelType, LicenseClass, VehicleStatus, VehicleType

PLATE_PATTERN = r"^(0[1-9]|[1-7][0-9]|8[01]) [A-Z]{1,3} [0-9]{2,4}$"
MAX_INT = 2_147_483_647  # largest value of the odometer_km column


def _not_zero_after_rounding(value: float) -> float:
    rounded = round(value, 2)  # the column keeps two decimals
    if rounded == 0:
        raise ValueError("Must be at least 0.01.")
    return rounded


TankCapacity = Annotated[float, Field(gt=0, le=300), AfterValidator(_not_zero_after_rounding)]


class NewVehicleRequest(BaseModel):
    """openapi.yaml · components.schemas.NewVehicle"""

    plate: str = Field(pattern=PLATE_PATTERN)
    brandModel: str | None = Field(default=None, max_length=80)
    type: VehicleType
    seatCount: int = Field(ge=1, le=60)
    fuelType: FuelType
    tankCapacityLiters: TankCapacity
    requiredLicenseClass: LicenseClass
    odometerKm: int = Field(ge=0, le=MAX_INT)
    modelYear: int | None = Field(default=None, ge=1990, le=2030)

    @property
    def tank_capacity(self) -> Decimal:
        return Decimal(str(self.tankCapacityLiters))


class VehicleUpdateRequest(BaseModel):
    """openapi.yaml · components.schemas.VehicleUpdate. Only the fields that are sent change; null is rejected."""

    brandModel: str = Field(default="", max_length=80)
    seatCount: int = Field(default=1, ge=1, le=60)
    tankCapacityLiters: TankCapacity = 1
    requiredLicenseClass: LicenseClass = LicenseClass.B
    modelYear: int = Field(default=1990, ge=1990, le=2030)

    def changes(self) -> dict[str, object]:
        """Column → new value, without the fields that were not sent (their defaults are never used)."""
        columns = {
            "brand_model": ("brandModel", self.brandModel),
            "seat_count": ("seatCount", self.seatCount),
            "tank_capacity_liters": ("tankCapacityLiters", Decimal(str(self.tankCapacityLiters))),
            "required_license_class": ("requiredLicenseClass", self.requiredLicenseClass.value),
            "model_year": ("modelYear", self.modelYear),
        }
        return {column: value for column, (name, value) in columns.items() if name in self.model_fields_set}


class VehicleStatusChangeRequest(BaseModel):
    """openapi.yaml · components.schemas.VehicleStatusChange"""

    status: VehicleStatus
    reason: str = Field(min_length=3, max_length=300)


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
