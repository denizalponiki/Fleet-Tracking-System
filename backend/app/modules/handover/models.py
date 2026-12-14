"""ORM models of the handover module. Subclass app.shared.db.Base. Private to this module."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base


class HandoverRecordModel(Base):
    """Table `handover_record` (docs/uml/er_diagram.md, migration 0001).

    Foreign keys to reservation and app_user and the CHECK constraints are created by the migration;
    those tables belong to other modules, so they are not declared here.
    """

    __tablename__ = "handover_record"
    __table_args__ = (UniqueConstraint("reservation_id", "type"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    reservation_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False)
    fuel_level_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    items: Mapped[list["HandoverItemModel"]] = relationship(cascade="all, delete-orphan")
    damages: Mapped[list["DamageReportModel"]] = relationship(cascade="all, delete-orphan")


class HandoverItemModel(Base):
    """Table `handover_item`; PRIMARY KEY (handover_id, code)."""

    __tablename__ = "handover_item"

    handover_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("handover_record.id", ondelete="CASCADE"), primary_key=True
    )
    code: Mapped[str] = mapped_column(String(50), primary_key=True)
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)


class DamageReportModel(Base):
    """Table `damage_report`; here the damages reported in a return (docs/uml/er_diagram.md)."""

    __tablename__ = "damage_report"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    vehicle_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    reservation_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    handover_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("handover_record.id"), nullable=True)
    area: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    photo_url: Mapped[str | None] = mapped_column(String, nullable=True)
    reported_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
