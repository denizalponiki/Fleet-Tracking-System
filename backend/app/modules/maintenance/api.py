"""Public facade of the maintenance module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.maintenance.domain import (
    MaintenanceAlertDTO,
    MaintenanceFinding,
    TripEvaluationResult,
    TripMaintenance,
)
from app.modules.maintenance.models import MaintenanceAlertModel, MaintenanceRecordModel
from app.modules.maintenance.service import assess_for_trip, evaluate_trip, on_trip_completed

__all__ = [
    "maintenance_costs",
    "count_open_alerts",
    "MaintenanceAlertDTO",
    "MaintenanceFinding",
    "TripEvaluationResult",
    "TripMaintenance",
    "assess_for_trip",
    "evaluate_trip",
    "on_trip_completed",
]


def maintenance_costs(session: Session, first: date, last: date) -> dict[UUID, Decimal]:
    m = MaintenanceRecordModel
    query = (
        select(m.vehicle_id, func.sum(m.cost))
        .where(m.performed_at.between(first, last), m.cost.is_not(None))
        .group_by(m.vehicle_id)
    )
    return dict(session.execute(query).all())


def count_open_alerts(session: Session) -> int:
    return (
        session.scalar(
            select(func.count())
            .select_from(MaintenanceAlertModel)
            .where(MaintenanceAlertModel.status == "OPEN")
        )
        or 0
    )
