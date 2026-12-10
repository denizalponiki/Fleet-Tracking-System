"""ORM models of the maintenance module. Subclass app.shared.db.Base. Private to this module."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class MaintenanceRuleModel(Base):
    """Table `maintenance_rule`. The default rules are inserted by the migration."""

    __tablename__ = "maintenance_rule"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    interval_km: Mapped[int | None]
    interval_months: Mapped[int | None]
    warn_km: Mapped[int | None]
    warn_days: Mapped[int | None]
    active: Mapped[bool] = mapped_column(default=True)


class MaintenancePlanModel(Base):
    """Table `maintenance_plan`: the last service of one rule on one vehicle.

    The foreign key to `vehicle` is created by the migration, because that table belongs to another module.
    """

    __tablename__ = "maintenance_plan"

    vehicle_id: Mapped[UUID] = mapped_column(primary_key=True)
    rule_id: Mapped[UUID] = mapped_column(ForeignKey("maintenance_rule.id"), primary_key=True)
    last_service_km: Mapped[int]
    last_service_date: Mapped[date]


class MaintenanceRecordModel(Base):
    """Table `maintenance_record`: a completed service (US-15).

    The foreign keys to `vehicle` and `app_user` are created by the migration; those tables belong to other modules.
    """

    __tablename__ = "maintenance_record"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    vehicle_id: Mapped[UUID]
    odometer_km: Mapped[int]
    performed_at: Mapped[date]
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    workshop: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))


class MaintenanceRecordRuleModel(Base):
    """Table `maintenance_record_rule`: the rules one record covers."""

    __tablename__ = "maintenance_record_rule"

    record_id: Mapped[UUID] = mapped_column(
        ForeignKey("maintenance_record.id", ondelete="CASCADE"), primary_key=True
    )
    rule_id: Mapped[UUID] = mapped_column(ForeignKey("maintenance_rule.id"), primary_key=True)


class MaintenanceAlertModel(Base):
    """Table `maintenance_alert` (state_diagrams.md §3). At most one OPEN alert per vehicle and rule."""

    __tablename__ = "maintenance_alert"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    vehicle_id: Mapped[UUID]
    rule_id: Mapped[UUID] = mapped_column(ForeignKey("maintenance_rule.id"))
    level: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="OPEN")
    message: Mapped[str] = mapped_column(Text)
    odometer_km_at_alert: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by_record_id: Mapped[UUID | None] = mapped_column(ForeignKey("maintenance_record.id"))
