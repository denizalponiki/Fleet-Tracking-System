"""Use cases of the handover module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

from app.modules.handover import domain
from app.modules.handover.domain import ChecklistItemResult, ChecklistTemplate, HandoverType
from app.modules.handover.models import HandoverItemModel, HandoverRecordModel
from app.shared.problems import DomainError
from app.shared.security import CurrentUser, Role

# ------------------------------------------------------------------ what handover needs from other modules


@dataclass(frozen=True)
class ReservationInfo:
    """From reservation/api.py `ReservationSummaryDTO` (agreed with the reservation owner)."""

    id: UUID
    vehicle_id: UUID
    requester_id: UUID
    status: str
    estimated_km: int


@dataclass(frozen=True)
class VehicleInfo:
    """From vehicle/api.py `VehicleSummaryDTO`."""

    id: UUID
    odometer_km: int
    status: str


@dataclass(frozen=True)
class UserInfo:
    """From identity/api.py `get_user_summary`."""

    id: UUID
    full_name: str


class OtherModules(Protocol):
    """Calls into reservation, vehicle and identity, always through their api.py (ADR-002 rule 2)."""

    def get_reservation(self, reservation_id: UUID) -> ReservationInfo | None: ...
    def activate_reservation(self, reservation_id: UUID) -> None: ...
    def get_vehicle(self, vehicle_id: UUID) -> VehicleInfo | None: ...
    def change_vehicle_status(
        self, vehicle_id: UUID, to_status: str, *, reason: str, changed_by: UUID
    ) -> None: ...
    def update_odometer(self, vehicle_id: UUID, odometer_km: int) -> None: ...
    def get_user(self, user_id: UUID) -> UserInfo: ...


class HandoverStore(Protocol):
    def add(self, record: HandoverRecordModel) -> HandoverRecordModel: ...


@dataclass(frozen=True)
class PickupInput:
    odometer_km: int
    fuel_level_percent: int
    items: list[ChecklistItemResult]
    notes: str | None


@dataclass(frozen=True)
class HandoverRecordView:
    record: HandoverRecordModel
    recorded_by: UserInfo


# ------------------------------------------------------------------ use cases


def list_checklist_templates() -> list[ChecklistTemplate]:
    """US-26 / US-27: the pickup and return checklist templates, pickup first."""
    return list(domain.list_templates())


def record_pickup(
    reservation_id: UUID,
    data: PickupInput,
    user: CurrentUser,
    store: HandoverStore,
    modules: OtherModules,
) -> HandoverRecordView:
    """US-26 (T-26.2): check the vehicle out. One transaction: record, reservation ACTIVE, vehicle IN_USE."""
    domain.ensure_known_unique_codes(HandoverType.PICKUP, data.items)

    reservation = modules.get_reservation(reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", f"No reservation with id {reservation_id}.")
    if user.role != Role.FLEET_MANAGER and user.id != reservation.requester_id:
        raise DomainError(
            403, "FORBIDDEN", "Only the driver of the reservation or a fleet manager can pick it up."
        )
    domain.ensure_can_pick_up(reservation.status)
    domain.ensure_checklist_complete(HandoverType.PICKUP, data.items)

    vehicle = modules.get_vehicle(reservation.vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"No vehicle with id {reservation.vehicle_id}.")
    domain.ensure_odometer_not_decreased(
        data.odometer_km, vehicle.odometer_km, "the vehicle's recorded mileage"
    )

    record = store.add(
        HandoverRecordModel(
            id=uuid4(),
            reservation_id=reservation.id,
            type=HandoverType.PICKUP.value,
            odometer_km=data.odometer_km,
            fuel_level_percent=data.fuel_level_percent,
            notes=data.notes,
            recorded_by=user.id,
            recorded_at=datetime.now(UTC),
            items=[HandoverItemModel(code=i.code, ok=i.ok, note=i.note) for i in data.items],
        )
    )
    modules.activate_reservation(reservation.id)
    modules.change_vehicle_status(vehicle.id, "IN_USE", reason="Pickup", changed_by=user.id)  # SD-5 step 13
    modules.update_odometer(vehicle.id, data.odometer_km)
    return HandoverRecordView(record=record, recorded_by=modules.get_user(user.id))
