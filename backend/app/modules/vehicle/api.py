"""Public facade of the vehicle module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class VehicleSummaryDTO:
    id: UUID
    plate: str
    type: str
    seat_count: int
    odometer_km: int
    status: str
    required_license_class: str = "B"


def get_vehicle(session: object | None, vehicle_id: UUID) -> VehicleSummaryDTO | None:
    """Temporary stand-in for US-08. The vehicle module replaces this with the fleet table."""
    del session, vehicle_id
    return None
