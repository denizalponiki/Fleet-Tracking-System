"""ORM models of the reporting module. Subclass app.shared.db.Base. Private to this module."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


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
