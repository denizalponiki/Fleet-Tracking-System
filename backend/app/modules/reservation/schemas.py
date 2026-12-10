"""Pydantic request/response models of the reservation module. They must match docs/openapi.yaml (tags: reservations, locations)."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReservationStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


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


class UserSummaryResponse(_Camel):
    id: UUID
    full_name: str = Field(alias="fullName")


class LocationResponse(_Camel):
    id: UUID
    name: str
    city: str
    distance_km_from_base: int = Field(alias="distanceKmFromBase")


class PassengerResponse(_Camel):
    user_id: UUID = Field(alias="userId")
    full_name: str = Field(alias="fullName")
    joined_at: datetime = Field(alias="joinedAt")


class ReservationResponse(_Camel):
    id: UUID
    vehicle: VehicleSummaryResponse
    requester: UserSummaryResponse
    destination: LocationResponse
    purpose: str
    start_at: datetime = Field(alias="startAt")
    end_at: datetime = Field(alias="endAt")
    estimated_km: int = Field(alias="estimatedKm")
    seats_needed: int = Field(alias="seatsNeeded")
    seats_available: int = Field(alias="seatsAvailable")
    allow_ride_sharing: bool = Field(alias="allowRideSharing")
    status: str
    passengers: list[PassengerResponse]
    created_at: datetime = Field(alias="createdAt")


class PageMetaResponse(BaseModel):
    page: int
    size: int
    totalElements: int
    totalPages: int


class ReservationPageResponse(BaseModel):
    content: list[ReservationResponse]
    page: PageMetaResponse
