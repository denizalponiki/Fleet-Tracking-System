"""Public facade of the maintenance module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects."""

from app.modules.maintenance.domain import (
    MaintenanceAlertDTO,
    MaintenanceFinding,
    TripEvaluationResult,
    TripMaintenance,
)
from app.modules.maintenance.service import assess_for_trip, evaluate_trip, on_trip_completed

__all__ = [
    "MaintenanceAlertDTO",
    "MaintenanceFinding",
    "TripEvaluationResult",
    "TripMaintenance",
    "assess_for_trip",
    "evaluate_trip",
    "on_trip_completed",
]
