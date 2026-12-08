"""Use cases of the maintenance module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from collections.abc import Mapping
from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modules.maintenance import repository
from app.modules.maintenance.domain import (
    EvaluationStatus,
    Rule,
    RuleEvaluation,
    TripMaintenance,
    VehicleMaintenanceStatus,
    assess_trip,
    by_criticality,
    evaluate,
    summarize,
)
from app.modules.maintenance.models import MaintenancePlanModel, MaintenanceRuleModel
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


def assess_for_trip(
    session: Session, vehicle_id: UUID, estimated_km: int, end_at: datetime
) -> TripMaintenance:
    """US-12: the maintenance rules that block this trip, and warnings for the ones that are due soon."""
    _, evaluations = _evaluate_vehicle(session, vehicle_id, _local_date(datetime.now(UTC)))
    return assess_trip(evaluations, estimated_km, end_at.astimezone(_LOCAL_ZONE))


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
