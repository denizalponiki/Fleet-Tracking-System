"""Use cases of the maintenance module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modules.maintenance import repository
from app.modules.maintenance.domain import (
    MAX_ODOMETER_STEP_KM,
    MILEAGE_WINDOW_DAYS,
    AlertLevel,
    AlertStatus,
    CalendarEntry,
    EvaluationStatus,
    MaintenanceAlertDTO,
    MaintenanceRecordResult,
    NewMaintenanceRecord,
    Rule,
    RuleEvaluation,
    TripEvaluationResult,
    TripMaintenance,
    VehicleMaintenanceStatus,
    alert_message,
    assess_trip,
    by_criticality,
    evaluate,
    expected_date,
    summarize,
    validation_error,
)
from app.modules.maintenance.models import (
    MaintenanceAlertModel,
    MaintenancePlanModel,
    MaintenanceRecordModel,
    MaintenanceRuleModel,
)
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import MaintenanceSummary, VehicleSummaryDTO
from app.shared.problems import DomainError

_LOCAL_ZONE = ZoneInfo("Europe/Istanbul")


def start_plans(
    session: Session, vehicle_id: UUID, odometer_km: int, added_at: datetime
) -> MaintenanceSummary:
    """US-07: one plan per active rule, starting from the vehicle's mileage and the local date."""
    today = _local_date(added_at)
    rules = repository.list_active_rules(session)
    repository.add_plans(
        session,
        [
            MaintenancePlanModel(
                vehicle_id=vehicle_id, rule_id=rule.id, last_service_km=odometer_km, last_service_date=today
            )
            for rule in rules
        ],
    )
    return summarize(evaluate(_to_rule(rule), odometer_km, today, odometer_km, today) for rule in rules)


def summarize_vehicles(
    session: Session, odometer_km_by_vehicle: Mapping[UUID, int], at: datetime
) -> dict[UUID, MaintenanceSummary]:
    """US-08: the maintenance summary of each vehicle, read with one query."""
    evaluations = _evaluate_vehicles(session, odometer_km_by_vehicle, _local_date(at))
    return {vehicle_id: summarize(items) for vehicle_id, items in evaluations.items()}


def get_maintenance_status(session: Session, vehicle_id: UUID, now: datetime) -> VehicleMaintenanceStatus:
    """US-11: remaining km and days of every active rule of the vehicle."""
    vehicle, evaluations = _evaluate_vehicle(session, vehicle_id, _local_date(now))
    evaluations = by_criticality(evaluations)
    return VehicleMaintenanceStatus(
        vehicle_id=vehicle_id,
        plate=vehicle.plate,
        odometer_km=vehicle.odometer_km,
        overall_status=evaluations[0].status if evaluations else EvaluationStatus.OK,
        evaluations=evaluations,
    )


def list_rules(session: Session) -> list[MaintenanceRuleModel]:
    """US-10: the maintenance rules, also the ones that are switched off."""
    return repository.list_rules(session)


def update_rule(
    session: Session, rule_id: UUID, changes: Mapping[str, Any], now: datetime
) -> MaintenanceRuleModel:
    """US-10: change the given columns of a rule, then evaluate every vehicle with the new intervals.

    The evaluation opens or raises alerts. An alert that is already open stays open, because only a
    maintenance record resolves it (state_diagrams.md §3).
    """
    rule = repository.get_rule_for_update(session, rule_id)
    if rule is None:
        raise DomainError(404, "NOT_FOUND", f"No maintenance rule with id {rule_id}.")
    for column, value in changes.items():
        setattr(rule, column, value)
    if rule.interval_km is None and rule.interval_months is None:
        raise validation_error("intervalKm", "A rule needs a km interval, a month interval or both.")
    session.flush()
    vehicles = vehicle_api.list_vehicles(session)
    # A vehicle added while the rule was switched off has no plan for it; start it now.
    planned = repository.vehicles_with_plan(session, rule_id)
    today = _local_date(now)
    repository.add_plans(
        session,
        [
            MaintenancePlanModel(
                vehicle_id=vehicle.id,
                rule_id=rule_id,
                last_service_km=vehicle.odometer_km,
                last_service_date=today,
            )
            for vehicle in vehicles
            if rule.active and vehicle.id not in planned
        ],
    )
    for vehicle in vehicles:
        evaluate_trip(session, vehicle.id, vehicle.odometer_km, now)
    return rule


# Km driven by each vehicle between two moments.
DrivenKmLookup = Callable[[Session, datetime, datetime], Mapping[UUID, int]]


def get_calendar(
    session: Session, start: date, end: date, now: datetime, driven_km: DrivenKmLookup
) -> list[CalendarEntry]:
    """US-16: the services expected from `start` to `end` (both included), sorted by date."""
    if start > end:
        raise validation_error("to", "The end date cannot be before the start date.")
    today = _local_date(now)
    vehicles = {vehicle.id: vehicle for vehicle in vehicle_api.list_vehicles(session)}
    evaluations = _evaluate_vehicles(session, {v.id: v.odometer_km for v in vehicles.values()}, today)
    recent_km = driven_km(session, now - timedelta(days=MILEAGE_WINDOW_DAYS), now)
    entries = []
    for vehicle_id, items in evaluations.items():
        for item in items:
            due, estimated = expected_date(item, today, recent_km.get(vehicle_id, 0))
            if due is not None and start <= due <= end:
                entries.append(
                    CalendarEntry(
                        vehicle_id=vehicle_id,
                        plate=vehicles[vehicle_id].plate,
                        rule_code=item.rule_code,
                        expected_date=due,
                        expected_km=item.next_due_km,
                        status=item.status,
                        estimated=estimated,
                    )
                )
    return sorted(entries, key=lambda entry: (entry.expected_date, entry.plate, entry.rule_code))


def assess_for_trip(
    session: Session, vehicle_id: UUID, estimated_km: int, end_at: datetime
) -> TripMaintenance:
    """US-12: the maintenance rules that block this trip, and warnings for the ones that are due soon."""
    _, evaluations = _evaluate_vehicle(session, vehicle_id, _local_date(datetime.now(UTC)))
    return assess_trip(evaluations, estimated_km, end_at.astimezone(_LOCAL_ZONE))


def evaluate_trip(session: Session, vehicle_id: UUID, odometer_km: int, at: datetime) -> TripEvaluationResult:
    """US-13: evaluate every active rule after a return and open or raise alerts (domain_events.md §2-3).

    `odometer_km` is the return mileage and `at` the time of the return. One OPEN alert per rule: a
    DUE_SOON alert is raised to DUE instead of opening a second one (state_diagrams.md §3). The
    vehicle status is not changed here; handover sets it once from `any_rule_due`.
    """
    vehicle = vehicle_api.get_vehicle(session, vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")
    today = _local_date(at)
    open_alerts = repository.open_alerts_by_rule(session, vehicle_id)
    evaluated = []
    for plan, rule in repository.list_active_plans(session, [vehicle_id]):
        item = evaluate(_to_rule(rule), plan.last_service_km, plan.last_service_date, odometer_km, today)
        evaluated.append((item, rule))
    order = {item.rule_code: index for index, item in enumerate(by_criticality(i for i, _ in evaluated))}

    changed: list[MaintenanceAlertModel] = []
    for item, rule in sorted(evaluated, key=lambda pair: order[pair[0].rule_code]):
        if item.status == EvaluationStatus.OK:
            continue
        alert = open_alerts.get(rule.id)
        if alert is None:
            alert = MaintenanceAlertModel(
                vehicle_id=vehicle_id,
                rule_id=rule.id,
                level=item.status.value,
                status=AlertStatus.OPEN.value,
                message=alert_message(item),
                odometer_km_at_alert=odometer_km,
                created_at=at,
            )
            repository.add_alert(session, alert)
        elif alert.level == AlertLevel.DUE_SOON and item.status == EvaluationStatus.DUE:
            alert.level = AlertLevel.DUE.value
            alert.message = alert_message(item)
            alert.odometer_km_at_alert = odometer_km
        else:
            continue
        changed.append(alert)
    session.flush()

    codes = {rule.id: rule.code for _, rule in evaluated}
    return TripEvaluationResult(
        vehicle_id=vehicle_id,
        any_rule_due=any(item.status == EvaluationStatus.DUE for item, _ in evaluated),
        alerts=tuple(_to_alert(alert, codes[alert.rule_id], vehicle.plate) for alert in changed),
    )


UserNameLookup = Callable[[Session, UUID], str | None]


def record_maintenance(
    session: Session, new: NewMaintenanceRecord, user_id: UUID, user_names: UserNameLookup
) -> MaintenanceRecordResult:
    """US-15: store the service, restart the intervals, resolve the alerts of those rules, and release
    an IN_MAINTENANCE vehicle when no rule is DUE any more (state_diagrams.md §1 and §3)."""
    vehicle = vehicle_api.get_vehicle(session, new.vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"No vehicle with id {new.vehicle_id}.")
    plans = {
        rule.code: (plan, rule) for plan, rule in repository.list_active_plans(session, [new.vehicle_id])
    }
    duplicates = sorted({code for code in new.rule_codes if new.rule_codes.count(code) > 1})
    if duplicates:
        raise validation_error("ruleCodes", f"Rule sent more than once: {', '.join(duplicates)}.")
    unknown = sorted(code for code in new.rule_codes if code not in plans)
    if unknown:
        raise validation_error(
            "ruleCodes", f"No active maintenance rule for this vehicle: {', '.join(unknown)}."
        )
    today = _local_date(datetime.now(UTC))
    if new.performed_at > today:
        raise validation_error("performedAt", "The service date cannot be in the future.")
    if new.odometer_km < vehicle.odometer_km:
        raise DomainError(
            422,
            "ODOMETER_DECREASED",
            f"The maintenance mileage ({new.odometer_km:,} km) cannot be lower than "
            f"the vehicle's recorded mileage ({vehicle.odometer_km:,} km).",
        )
    step_km = new.odometer_km - vehicle.odometer_km
    if step_km > MAX_ODOMETER_STEP_KM:
        raise validation_error(
            "odometerKm",
            f"The entered mileage ({new.odometer_km:,} km) is {step_km:,} km above the vehicle's recorded "
            f"mileage ({vehicle.odometer_km:,} km); at most {MAX_ODOMETER_STEP_KM:,} km is accepted. "
            "Check the reading.",
        )
    user_name = user_names(session, user_id)
    if user_name is None:
        raise DomainError(404, "NOT_FOUND", f"No user with id {user_id}.")

    if new.odometer_km > vehicle.odometer_km:
        vehicle_api.update_odometer(session, new.vehicle_id, new.odometer_km)
    record = MaintenanceRecordModel(
        vehicle_id=new.vehicle_id,
        odometer_km=new.odometer_km,
        performed_at=new.performed_at,
        cost=new.cost,
        workshop=new.workshop,
        notes=new.notes,
        recorded_by=user_id,
    )
    rule_ids = [plans[code][1].id for code in new.rule_codes]
    repository.add_record(session, record, rule_ids)
    for code in new.rule_codes:
        plan, _ = plans[code]
        plan.last_service_km = new.odometer_km
        plan.last_service_date = new.performed_at

    open_alerts = repository.open_alerts_by_rule(session, new.vehicle_id)
    resolved: list[UUID] = []
    for rule_id in rule_ids:
        alert = open_alerts.get(rule_id)
        if alert is not None:
            alert.status = AlertStatus.RESOLVED.value
            alert.resolved_at = datetime.now(UTC)
            alert.resolved_by_record_id = record.id
            resolved.append(alert.id)
    session.flush()

    status = vehicle.status
    if status == "IN_MAINTENANCE":
        evaluations = _evaluate_vehicles(session, {new.vehicle_id: new.odometer_km}, today)[new.vehicle_id]
        if all(item.status != EvaluationStatus.DUE for item in evaluations):
            vehicle_api.change_vehicle_status(
                session, new.vehicle_id, "AVAILABLE", reason="Maintenance recorded", changed_by=user_id
            )
            status = "AVAILABLE"
    return MaintenanceRecordResult(
        id=record.id,
        record=new,
        recorded_by_id=user_id,
        recorded_by_name=user_name,
        resolved_alert_ids=tuple(resolved),
        vehicle_status=status,
    )


def list_records(
    session: Session, vehicle_id: UUID, user_names: UserNameLookup
) -> list[MaintenanceRecordResult]:
    """US-17: the services of a vehicle, newest first. `vehicle_status` is the current status."""
    vehicle = vehicle_api.get_vehicle(session, vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")
    records = repository.list_records(session, vehicle_id)
    codes = repository.rule_codes_by_record(session, vehicle_id)
    alerts = repository.resolved_alerts_by_record(session, vehicle_id)
    names = {user_id: user_names(session, user_id) or "" for user_id in {r.recorded_by for r in records}}
    return [
        MaintenanceRecordResult(
            id=record.id,
            record=NewMaintenanceRecord(
                vehicle_id=vehicle_id,
                rule_codes=tuple(codes.get(record.id, ())),
                odometer_km=record.odometer_km,
                performed_at=record.performed_at,
                cost=record.cost,
                workshop=record.workshop,
                notes=record.notes,
            ),
            recorded_by_id=record.recorded_by,
            recorded_by_name=names[record.recorded_by],
            resolved_alert_ids=tuple(alerts.get(record.id, ())),
            vehicle_status=vehicle.status,
        )
        for record in records
    ]


def on_trip_completed(event: Any, session: Session) -> TripEvaluationResult:
    """Handler of handover's TripCompletedEvent, subscribed in app.main (docs/domain_events.md §2).

    maintenance is below handover in ADR-002, so it does not import the event class; it reads the
    fields `vehicle_id`, `odometer_km` and `occurred_at` by name.
    """
    return evaluate_trip(session, event.vehicle_id, event.odometer_km, event.occurred_at)


def list_alerts(
    session: Session,
    status: AlertStatus | None,
    level: AlertLevel | None,
    vehicle_id: UUID | None,
    page: int,
    size: int,
) -> tuple[list[MaintenanceAlertDTO], int]:
    """US-14: one page of alerts, newest first, and the total number (also the notification badge, ADR-006)."""
    rows, total = repository.find_alerts(session, status, level, vehicle_id, page, size)
    plates: dict[UUID, str] = {}
    for alert, _ in rows:
        if alert.vehicle_id not in plates:
            vehicle = vehicle_api.get_vehicle(session, alert.vehicle_id)
            plates[alert.vehicle_id] = "" if vehicle is None else vehicle.plate
    return [_to_alert(alert, code, plates[alert.vehicle_id]) for alert, code in rows], total


def _to_alert(model: MaintenanceAlertModel, rule_code: str, plate: str) -> MaintenanceAlertDTO:
    return MaintenanceAlertDTO(
        id=model.id,
        vehicle_id=model.vehicle_id,
        plate=plate,
        rule_code=rule_code,
        level=model.level,
        status=model.status,
        message=model.message,
        odometer_km_at_alert=model.odometer_km_at_alert,
        created_at=model.created_at,
        resolved_at=model.resolved_at,
    )


def _evaluate_vehicle(
    session: Session, vehicle_id: UUID, today: date
) -> tuple[VehicleSummaryDTO, list[RuleEvaluation]]:
    vehicle = vehicle_api.get_vehicle(session, vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")
    return vehicle, _evaluate_vehicles(session, {vehicle_id: vehicle.odometer_km}, today)[vehicle_id]


def _evaluate_vehicles(
    session: Session, odometer_km_by_vehicle: Mapping[UUID, int], today: date
) -> dict[UUID, list[RuleEvaluation]]:
    evaluations: dict[UUID, list[RuleEvaluation]] = {vehicle_id: [] for vehicle_id in odometer_km_by_vehicle}
    for plan, rule in repository.list_active_plans(session, odometer_km_by_vehicle.keys()):
        odometer_km = odometer_km_by_vehicle[plan.vehicle_id]
        evaluations[plan.vehicle_id].append(
            evaluate(_to_rule(rule), plan.last_service_km, plan.last_service_date, odometer_km, today)
        )
    return evaluations


def _local_date(moment: datetime) -> date:
    return moment.astimezone(_LOCAL_ZONE).date()


def _to_rule(model: MaintenanceRuleModel) -> Rule:
    return Rule(
        code=model.code,
        name=model.name,
        interval_km=model.interval_km,
        interval_months=model.interval_months,
        warn_km=model.warn_km,
        warn_days=model.warn_days,
    )
