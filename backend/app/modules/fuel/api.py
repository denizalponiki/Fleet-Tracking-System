"""Public facade of the fuel module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.fuel.models import FuelReceipt


def fuel_totals(session: Session, start: datetime, end: datetime) -> dict[UUID, tuple[Decimal, Decimal]]:
    f = FuelReceipt
    query = (
        select(f.vehicle_id, func.sum(f.liters), func.sum(f.total_price))
        .where(f.filled_at >= start, f.filled_at < end)
        .group_by(f.vehicle_id)
    )
    return {vehicle: (liters, cost) for vehicle, liters, cost in session.execute(query)}
