"""ORM models of the identity module. Subclass app.shared.db.Base. Private to this module."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class UserModel(Base):
    __tablename__ = "app_user"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )


class DriverProfileModel(Base):
    __tablename__ = "driver_profile"

    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("app_user.id", ondelete="CASCADE"),
        primary_key=True,
    )
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    employee_no: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)


class DrivingLicenseModel(Base):
    __tablename__ = "driving_license"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    driver_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("driver_profile.user_id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    license_class: Mapped[str] = mapped_column(String(8), nullable=False)
    license_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    issued_at: Mapped[date] = mapped_column(Date, nullable=False)
    expires_at: Mapped[date] = mapped_column(Date, nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verified_by: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("app_user.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
