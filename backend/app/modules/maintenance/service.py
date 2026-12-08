"""Use cases of the maintenance module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from collections.abc import Mapping
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modules.maintenance import repository
from app.modules.maintenance.domain import Rule, RuleEvaluation, evaluate, summarize
from app.modules.maintenance.models import MaintenancePlanModel, MaintenanceRuleModel
from app.modules.vehicle.api import MaintenanceSummary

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
    today = _local_date(at)
    evaluations: dict[UUID, list[RuleEvaluation]] = {vehicle_id: [] for vehicle_id in odometer_km_by_vehicle}
    for plan, rule in repository.list_active_plans(session, odometer_km_by_vehicle.keys()):
        odometer_km = odometer_km_by_vehicle[plan.vehicle_id]
        evaluations[plan.vehicle_id].append(
            evaluate(_to_rule(rule), plan.last_service_km, plan.last_service_date, odometer_km, today)
        )
    return {vehicle_id: summarize(items) for vehicle_id, items in evaluations.items()}


def _local_date(moment: datetime) -> date:
    return moment.astimezone(_LOCAL_ZONE).date()


def _to_rule(model: MaintenanceRuleModel) -> Rule:
    return Rule(
        code=model.code,
        interval_km=model.interval_km,
        interval_months=model.interval_months,
        warn_km=model.warn_km,
        warn_days=model.warn_days,
    )
