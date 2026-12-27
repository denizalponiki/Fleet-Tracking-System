"""ORM models of the fuel module. Subclass app.shared.db.Base. Private to this module."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class FuelReceipt(Base):
    """Table `fuel_receipt` (docs/uml/er_diagram.md).

    Foreign keys to vehicle, reservation and app_user, and the CHECK constraints, are created by the
    Alembic migration. They are not declared here because those tables belong to other modules.
    """

    __tablename__ = "fuel_receipt"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    vehicle_id: Mapped[UUID] = mapped_column(nullable=False)
    reservation_id: Mapped[UUID | None] = mapped_column(nullable=True)
    liters: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    total_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False)
    full_tank: Mapped[bool] = mapped_column(Boolean, nullable=False)
    station: Mapped[str | None] = mapped_column(String(120), nullable=True)
    filled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_by: Mapped[UUID] = mapped_column(nullable=False)


class FuelAnomaly(Base):
    """Table `fuel_anomaly`: at most one anomaly per receipt (its primary key is the receipt id)."""

    __tablename__ = "fuel_anomaly"

    receipt_id: Mapped[UUID] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String, nullable=False)
    measured_l_per_100km: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    baseline_l_per_100km: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    deviation_percent: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Expense(Base):
    """Existing expense table from migration 0001."""

    __tablename__ = "expense"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    vehicle_id: Mapped[UUID]
    reservation_id: Mapped[UUID | None]
    category: Mapped[str]
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    spent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    description: Mapped[str | None]
    recorded_by: Mapped[UUID]
