"""Use cases of the maintenance module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modules.maintenance import repository
from app.modules.maintenance.domain import Rule, evaluate, summarize
from app.modules.maintenance.models import MaintenancePlanModel, MaintenanceRuleModel
from app.modules.vehicle.api import MaintenanceSummary

_LOCAL_ZONE = ZoneInfo("Europe/Istanbul")


def start_plans(
    session: Session, vehicle_id: UUID, odometer_km: int, added_at: datetime
) -> MaintenanceSummary:
    """US-07: one plan per active rule, starting from the vehicle's mileage and the local date."""
    today = added_at.astimezone(_LOCAL_ZONE).date()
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


def _to_rule(model: MaintenanceRuleModel) -> Rule:
    return Rule(
        code=model.code,
        interval_km=model.interval_km,
        interval_months=model.interval_months,
        warn_km=model.warn_km,
        warn_days=model.warn_days,
    )
