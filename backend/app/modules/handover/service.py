"""Use cases of the handover module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

from app.modules.handover import domain
from app.modules.handover.domain import ChecklistItemResult, ChecklistTemplate, HandoverType, NewDamage
from app.modules.handover.events import TripCompletedEvent
from app.modules.handover.models import DamageReportModel, HandoverItemModel, HandoverRecordModel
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
    start_at: datetime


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


@dataclass(frozen=True)
class AlertInfo:
    """From maintenance/api.py `MaintenanceAlertDTO` (openapi.yaml MaintenanceAlert)."""

    id: UUID
    vehicle_id: UUID
    plate: str
    rule_code: str
    level: str
    status: str
    message: str
    odometer_km_at_alert: int | None
    created_at: datetime
    resolved_at: datetime | None


@dataclass(frozen=True)
class TripEvaluation:
    """From maintenance/api.py `TripEvaluationResult`, returned through the event bus."""

    any_rule_due: bool
    alerts: tuple[AlertInfo, ...]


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
    def complete_reservation(self, reservation_id: UUID) -> None: ...
    def publish_trip_completed(self, event: TripCompletedEvent) -> TripEvaluation: ...


class HandoverStore(Protocol):
    def add(self, record: HandoverRecordModel) -> HandoverRecordModel: ...
    def find(self, reservation_id: UUID, handover_type: str) -> HandoverRecordModel | None: ...
    def add_damage(self, damage: DamageReportModel) -> DamageReportModel: ...
    def list_damages(self, vehicle_id: UUID) -> list[DamageReportModel]: ...
    def has_severe_damage_since(self, vehicle_id: UUID, since: datetime) -> bool: ...


@dataclass(frozen=True)
class PickupInput:
    odometer_km: int
    fuel_level_percent: int
    items: list[ChecklistItemResult]
    notes: str | None


@dataclass(frozen=True)
class ReturnInput:
    odometer_km: int
    fuel_level_percent: int
    items: list[ChecklistItemResult]
    damages: list[NewDamage]
    notes: str | None


@dataclass(frozen=True)
class HandoverRecordView:
    record: HandoverRecordModel
    recorded_by: UserInfo


@dataclass(frozen=True)
class ReturnView:
    handover: HandoverRecordView
    trip_km: int
    km_limit_exceeded: bool
    vehicle_status: str
    maintenance_alerts: tuple[AlertInfo, ...]


@dataclass(frozen=True)
class DamageInput:
    vehicle_id: UUID
    reservation_id: UUID | None
    damage: NewDamage


@dataclass(frozen=True)
class DamageView:
    report: DamageReportModel
    reported_by: UserInfo


# ------------------------------------------------------------------ use cases


def list_checklist_templates() -> list[ChecklistTemplate]:
    """US-26 / US-27: the pickup and return checklist templates, pickup first."""
    return list(domain.list_templates())


def _reservation_for(
    reservation_id: UUID, user: CurrentUser, modules: OtherModules, action: str
) -> ReservationInfo:
    reservation = modules.get_reservation(reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", f"No reservation with id {reservation_id}.")
    if user.role != Role.FLEET_MANAGER and user.id != reservation.requester_id:
        raise DomainError(
            403, "FORBIDDEN", f"Only the driver of the reservation or a fleet manager can {action}."
        )
    return reservation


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
    now = datetime.now(UTC)
    domain.ensure_pickup_window_open(reservation.start_at, now)
    domain.ensure_checklist_complete(HandoverType.PICKUP, data.items)

    vehicle = modules.get_vehicle(reservation.vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"No vehicle with id {reservation.vehicle_id}.")
    domain.ensure_odometer_not_decreased(
        data.odometer_km, vehicle.odometer_km, "the vehicle's recorded mileage"
    )
    domain.ensure_plausible_odometer(data.odometer_km, vehicle.odometer_km, "the vehicle's recorded mileage")

    record = store.add(
        HandoverRecordModel(
            id=uuid4(),
            reservation_id=reservation.id,
            type=HandoverType.PICKUP.value,
            odometer_km=data.odometer_km,
            fuel_level_percent=data.fuel_level_percent,
            notes=data.notes,
            recorded_by=user.id,
            recorded_at=now,
            items=[HandoverItemModel(code=i.code, ok=i.ok, note=i.note) for i in data.items],
        )
    )
    modules.activate_reservation(reservation.id)
    modules.change_vehicle_status(vehicle.id, "IN_USE", reason="Pickup", changed_by=user.id)  # SD-5 step 13
    modules.update_odometer(vehicle.id, data.odometer_km)
    return HandoverRecordView(record=record, recorded_by=modules.get_user(user.id))


def record_return(
    reservation_id: UUID,
    data: ReturnInput,
    user: CurrentUser,
    store: HandoverStore,
    modules: OtherModules,
) -> ReturnView:
    """US-27 (T-27.1 – T-27.3): check the vehicle in, in one transaction (docs/domain_events.md §4).

    Record and damages, vehicle odometer, reservation COMPLETED, TripCompletedEvent to maintenance,
    then the final vehicle status, set once from IN_USE (§3).
    """
    domain.ensure_known_unique_codes(HandoverType.RETURN, data.items)

    reservation = _reservation_for(reservation_id, user, modules, "return it")
    domain.ensure_can_return(reservation.status)
    domain.ensure_checklist_complete(HandoverType.RETURN, data.items)

    pickup = store.find(reservation.id, HandoverType.PICKUP.value)
    if pickup is None:
        raise DomainError(
            409, "INVALID_RESERVATION_STATE", "The reservation has no pickup record to return against."
        )
    trip_km = domain.trip_km(pickup.odometer_km, data.odometer_km)  # 422 ODOMETER_DECREASED
    domain.ensure_plausible_odometer(data.odometer_km, pickup.odometer_km, "the pickup mileage")
    km_limit_exceeded = domain.is_km_limit_exceeded(trip_km, reservation.estimated_km)
    # SM-1: a SEVERE damage reported during the trip (POST /damage-reports) counts at the return.
    severe_damage = domain.severe_damage_reported(data.damages) or store.has_severe_damage_since(
        reservation.vehicle_id, pickup.recorded_at
    )

    now = datetime.now(UTC)
    record = store.add(
        HandoverRecordModel(
            id=uuid4(),
            reservation_id=reservation.id,
            type=HandoverType.RETURN.value,
            odometer_km=data.odometer_km,
            fuel_level_percent=data.fuel_level_percent,
            notes=data.notes,
            recorded_by=user.id,
            recorded_at=now,
            items=[HandoverItemModel(code=i.code, ok=i.ok, note=i.note) for i in data.items],
            damages=[
                DamageReportModel(
                    id=uuid4(),
                    vehicle_id=reservation.vehicle_id,
                    reservation_id=reservation.id,
                    area=d.area,
                    severity=d.severity,
                    description=d.description,
                    photo_url=d.photo_url,
                    reported_by=user.id,
                    reported_at=now,
                )
                for d in data.damages
            ],
        )
    )
    modules.update_odometer(reservation.vehicle_id, data.odometer_km)
    modules.complete_reservation(reservation.id)
    evaluation = modules.publish_trip_completed(
        TripCompletedEvent(
            reservation_id=reservation.id,
            vehicle_id=reservation.vehicle_id,
            odometer_km=data.odometer_km,
            trip_km=trip_km,
            severe_damage_reported=severe_damage,
            occurred_at=now,
        )
    )
    final_status = domain.final_vehicle_status(severe_damage, evaluation.any_rule_due)
    modules.change_vehicle_status(
        reservation.vehicle_id,
        final_status,
        reason=domain.return_status_reason(final_status),
        changed_by=user.id,
    )
    return ReturnView(
        handover=HandoverRecordView(record=record, recorded_by=modules.get_user(user.id)),
        trip_km=trip_km,
        km_limit_exceeded=km_limit_exceeded,
        vehicle_status=final_status,
        maintenance_alerts=evaluation.alerts,
    )


def report_damage(
    data: DamageInput, user: CurrentUser, store: HandoverStore, modules: OtherModules
) -> DamageView:
    """US-28 (T-28.1): save a damage found outside a handover; any signed-in user can report one."""
    vehicle = modules.get_vehicle(data.vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"No vehicle with id {data.vehicle_id}.")
    if data.reservation_id is not None:
        reservation = modules.get_reservation(data.reservation_id)
        if reservation is None:
            raise DomainError(404, "NOT_FOUND", f"No reservation with id {data.reservation_id}.")
        if reservation.vehicle_id != vehicle.id:
            message = "The reservation is for another vehicle."
            raise DomainError(
                400, "VALIDATION_ERROR", message, errors=[{"field": "reservationId", "message": message}]
            )

    report = store.add_damage(
        DamageReportModel(
            id=uuid4(),
            vehicle_id=vehicle.id,
            reservation_id=data.reservation_id,
            area=data.damage.area,
            severity=data.damage.severity,
            description=data.damage.description,
            photo_url=data.damage.photo_url,
            reported_by=user.id,
            reported_at=datetime.now(UTC),
        )
    )
    if domain.damage_changes_vehicle_status(data.damage.severity, vehicle.status):
        modules.change_vehicle_status(
            vehicle.id, "OUT_OF_SERVICE", reason="Severe damage reported", changed_by=user.id
        )
    return DamageView(report=report, reported_by=modules.get_user(user.id))


def list_vehicle_damages(vehicle_id: UUID, store: HandoverStore, modules: OtherModules) -> list[DamageView]:
    """US-28 (T-28.2): the vehicle's damage history, newest first."""
    if modules.get_vehicle(vehicle_id) is None:
        raise DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")
    reports = store.list_damages(vehicle_id)
    reporters = {user_id: modules.get_user(user_id) for user_id in {r.reported_by for r in reports}}
    return [DamageView(report=r, reported_by=reporters[r.reported_by]) for r in reports]
