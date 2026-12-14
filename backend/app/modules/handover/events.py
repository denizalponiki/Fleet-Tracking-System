"""Domain events published by the handover module and handlers it subscribes on app.shared.events.bus."""

from dataclasses import dataclass
from uuid import UUID

from app.shared.events import DomainEvent


@dataclass(frozen=True, kw_only=True)
class TripCompletedEvent(DomainEvent):
    """Published once per successful return (US-27, docs/domain_events.md §2).

    `maintenance` evaluates its rules on it; `app/main.py` subscribes the handler (D8).
    """

    reservation_id: UUID
    vehicle_id: UUID
    odometer_km: int
    trip_km: int
    severe_damage_reported: bool
