"""Pydantic models for the carpool module. They must match docs/openapi.yaml."""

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
    cancel_reason: str | None = Field(default=None, alias="cancelReason")
