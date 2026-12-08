"""Domain events published by the vehicle module and handlers it subscribes on app.shared.events.bus."""

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from app.shared.events import DomainEvent


@dataclass(frozen=True, kw_only=True)
class VehicleAddedEvent(DomainEvent):
    """US-07: a vehicle was added. `maintenance` starts its plans and returns a MaintenanceSummary."""

    vehicle_id: UUID
    odometer_km: int


@dataclass(frozen=True, kw_only=True)
class VehiclesReadEvent(DomainEvent):
    """US-08: vehicles were read. `maintenance` returns a MaintenanceSummary for each vehicle id."""

    odometer_km_by_vehicle: Mapping[UUID, int]
