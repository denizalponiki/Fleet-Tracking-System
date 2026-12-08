"""Domain events published by the maintenance module and handlers it subscribes on app.shared.events.bus."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.maintenance import service
from app.modules.vehicle.api import MaintenanceSummary, VehicleAddedEvent, VehiclesReadEvent
from app.shared.events import bus


def on_vehicle_added(event: VehicleAddedEvent, session: Session) -> MaintenanceSummary:
    return service.start_plans(session, event.vehicle_id, event.odometer_km, event.occurred_at)


def on_vehicles_read(event: VehiclesReadEvent, session: Session) -> dict[UUID, MaintenanceSummary]:
    return service.summarize_vehicles(session, event.odometer_km_by_vehicle, event.occurred_at)


bus.subscribe(VehicleAddedEvent, on_vehicle_added)
bus.subscribe(VehiclesReadEvent, on_vehicles_read)
