"""Pydantic request/response models of the reservation module. They must match docs/openapi.yaml (tags: reservations, locations)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _Camel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class Location(BaseModel):
    """Location schema: id, name, city, distanceKmFromBase."""

    id: UUID
    name: str
    city: str
    distanceKmFromBase: int


class VehicleSummaryResponse(_Camel):
    id: UUID
    plate: str
    type: str
    seat_count: int = Field(alias="seatCount")
    odometer_km: int = Field(alias="odometerKm")
    status: str


class ReasonResponse(BaseModel):
    code: str
    message: str


class VehicleOptionResponse(BaseModel):
    vehicle: VehicleSummaryResponse
    score: float
    warnings: list[ReasonResponse]


class BlockedVehicleResponse(BaseModel):
    vehicle: VehicleSummaryResponse
    reasons: list[ReasonResponse]


class RecommendationQueryResponse(_Camel):
    start_at: datetime = Field(alias="startAt")
    end_at: datetime = Field(alias="endAt")
    seats: int
    estimated_km: int = Field(alias="estimatedKm")
    destination_id: UUID | None = Field(default=None, alias="destinationId")


class RecommendationResultResponse(BaseModel):
    query: RecommendationQueryResponse
    recommended: list[VehicleOptionResponse]
    blocked: list[BlockedVehicleResponse]
