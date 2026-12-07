"""Public facade of the maintenance module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class MaintenanceFinding:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class TripMaintenance:
    blocks: tuple[MaintenanceFinding, ...] = ()
    warnings: tuple[MaintenanceFinding, ...] = ()


def assess_for_trip(vehicle_id: UUID, estimated_km: int, end_at: datetime) -> TripMaintenance:
    """Temporary stand-in for US-12. Nothing is blocked until the rule engine is merged."""
    del vehicle_id, estimated_km, end_at
    return TripMaintenance()
