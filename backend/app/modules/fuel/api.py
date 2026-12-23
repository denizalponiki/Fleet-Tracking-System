"""Public facade of the fuel module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.fuel.models import Expense, FuelReceipt


def fuel_totals(session: Session, start: datetime, end: datetime) -> dict[UUID, tuple[Decimal, Decimal]]:
    f = FuelReceipt
    query = (
        select(f.vehicle_id, func.sum(f.liters), func.sum(f.total_price))
        .where(f.filled_at >= start, f.filled_at < end)
        .group_by(f.vehicle_id)
    )
    return {vehicle: (liters, cost) for vehicle, liters, cost in session.execute(query)}


def expense_totals(session: Session, start: datetime, end: datetime) -> dict[UUID, Decimal]:
    query = (
        select(Expense.vehicle_id, func.sum(Expense.amount))
        .where(Expense.spent_at >= start, Expense.spent_at < end)
        .group_by(Expense.vehicle_id)
    )
    return dict(session.execute(query).all())


def average_consumption(session: Session, vehicles: list[UUID], end: datetime) -> dict[UUID, Decimal]:
    """Distance-weighted L/100 km across completed full-tank intervals."""
    f = FuelReceipt
    query = (
        select(f.vehicle_id, f.odometer_km, f.liters, f.full_tank)
        .where(f.vehicle_id.in_(vehicles), f.filled_at < end)
        .order_by(f.vehicle_id, f.filled_at, f.odometer_km, f.id)
    )
    rates = {}
    current = None
    for vehicle, km, liters, full in session.execute(query):
        if vehicle != current:
            current = vehicle
            anchor = None
            pending = total = Decimal(0)
            distance = 0
        if anchor is not None:
            pending += liters
        if not full:
            continue
        if anchor is not None and km > anchor:
            total += pending
            distance += km - anchor
            rates[vehicle] = total * 100 / distance
        anchor = km
        pending = Decimal(0)
    return rates
