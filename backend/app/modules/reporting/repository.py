"""SQLAlchemy queries for the reporting module's own tables (docs/uml/er_diagram.md §3)."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.reporting.models import Expense


def expenses(session: Session, start: datetime, end: datetime) -> dict[UUID, Decimal]:
    query = (
        select(Expense.vehicle_id, func.sum(Expense.amount))
        .where(Expense.spent_at >= start, Expense.spent_at < end)
        .group_by(Expense.vehicle_id)
    )
    return dict(session.execute(query).all())
