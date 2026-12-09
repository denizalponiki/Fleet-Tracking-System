"""ORM models of the maintenance module. Subclass app.shared.db.Base. Private to this module."""

from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Text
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
