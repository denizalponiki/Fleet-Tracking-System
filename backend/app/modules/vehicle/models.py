"""ORM models of the vehicle module. Subclass app.shared.db.Base. Private to this module."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Numeric, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class VehicleModel(Base):
    """Table `vehicle` (docs/uml/er_diagram.md). The CHECK constraints are created by the migration."""

    __tablename__ = "vehicle"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    plate: Mapped[str] = mapped_column(Text, unique=True)
    brand_model: Mapped[str | None] = mapped_column(Text)
    vehicle_type: Mapped[str] = mapped_column(Text)
    seat_count: Mapped[int]
    fuel_type: Mapped[str] = mapped_column(Text)
    tank_capacity_liters: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    required_license_class: Mapped[str] = mapped_column(Text)
    odometer_km: Mapped[int]
    model_year: Mapped[int | None]
    status: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))


class VehicleStatusChangeModel(Base):
    """Table `vehicle_status_change`: audit trail of the status state machine (migration 0001).

    The foreign key to app_user is created by the migration; that table belongs to identity.
    """

    __tablename__ = "vehicle_status_change"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    vehicle_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("vehicle.id", ondelete="CASCADE"))
    from_status: Mapped[str] = mapped_column(Text)
    to_status: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    changed_by: Mapped[UUID | None] = mapped_column(Uuid)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
