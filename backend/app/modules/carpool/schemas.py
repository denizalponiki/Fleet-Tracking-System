"""Pydantic models for ride matching. They must match docs/openapi.yaml RideMatch."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _Camel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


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


class RideMatchResponse(_Camel):
    reservation_id: UUID = Field(alias="reservationId")
    vehicle: VehicleSummaryResponse
    driver: UserSummaryResponse
    destination: LocationResponse
    start_at: datetime = Field(alias="startAt")
    end_at: datetime = Field(alias="endAt")
    seats_available: int = Field(alias="seatsAvailable")
    departure_diff_minutes: int = Field(alias="departureDiffMinutes")
