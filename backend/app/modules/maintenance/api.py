"""Public facade of the maintenance module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects."""

from app.modules.maintenance.domain import MaintenanceFinding, TripMaintenance
from app.modules.maintenance.service import assess_for_trip

__all__ = ["MaintenanceFinding", "TripMaintenance", "assess_for_trip"]
