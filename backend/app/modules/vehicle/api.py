"""Public facade of the vehicle module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class VehicleSummaryDTO:
    """Fields the recommendation and reservation flows need from a vehicle."""

    id: UUID
    plate: str
    type: str
    seat_count: int
    odometer_km: int
    status: str
    required_license_class: str = "B"


def list_vehicles(session: Session) -> list[VehicleSummaryDTO]:
    """Temporary stand-in for US-08.

    The vehicle module replaces this with the fleet table. Until then the fleet is empty,
    and tests or a later implementation supply the vehicles.
    """
    del session
    return []
