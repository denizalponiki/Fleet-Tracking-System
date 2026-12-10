"""ORM models of the reservation module. Subclass app.shared.db.Base. Private to this module."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class LocationModel(Base):
    __tablename__ = "location"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    distance_km_from_base: Mapped[int] = mapped_column(Integer, nullable=False)


class ReservationModel(Base):
    __tablename__ = "reservation"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    vehicle_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    requester_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("app_user.id"), nullable=False, index=True)
    destination_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("location.id"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(200), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    estimated_km: Mapped[int] = mapped_column(Integer, nullable=False)
    seats_needed: Mapped[int] = mapped_column(Integer, nullable=False)
    allow_ride_sharing: Mapped[bool] = mapped_column(nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="CONFIRMED")
    cancel_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )


class RidePassengerModel(Base):
    __tablename__ = "ride_passenger"

    reservation_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("reservation.id"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("app_user.id"), primary_key=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
