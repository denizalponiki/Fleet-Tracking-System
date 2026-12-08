"""Entities, value objects and business rules of the maintenance module. Raise app.shared.problems.DomainError with an ErrorCode."""

from calendar import monthrange
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from uuid import UUID

from app.modules.vehicle.api import MaintenanceSummary


class EvaluationStatus(StrEnum):
    OK = "OK"
    DUE_SOON = "DUE_SOON"
    DUE = "DUE"


_SEVERITY = {EvaluationStatus.DUE: 0, EvaluationStatus.DUE_SOON: 1, EvaluationStatus.OK: 2}


@dataclass(frozen=True)
class Rule:
    """A service interval in km, in months, or both (whichever comes first)."""

    code: str
    name: str
    interval_km: int | None
    interval_months: int | None
    warn_km: int | None
    warn_days: int | None


@dataclass(frozen=True)
class RuleEvaluation:
    rule_code: str
    rule_name: str
    status: EvaluationStatus
    last_service_km: int | None  # None for a rule without a km interval
    last_service_date: date
    next_due_km: int | None
    next_due_date: date | None
    remaining_km: int | None  # negative when the service is overdue
    remaining_days: int | None
    share_left: float  # part of the interval that is left; compares km rules with date rules


def add_months(start: date, months: int) -> date:
    """Same day `months` later, or the last day of that month if it is shorter."""
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    month += 1
    return date(year, month, min(start.day, monthrange(year, month)[1]))


def evaluate(
    rule: Rule, last_service_km: int, last_service_date: date, odometer_km: int, today: date
) -> RuleEvaluation:
    """DUE when the km or date interval is reached, DUE_SOON inside `warn_km` / `warn_days` (state_diagrams.md)."""
    statuses: list[EvaluationStatus] = []
    shares: list[float] = []
    next_due_km = next_due_date = remaining_km = remaining_days = None
    if rule.interval_km is not None:
        next_due_km = last_service_km + rule.interval_km
        remaining_km = next_due_km - odometer_km
        statuses.append(_status(remaining_km, rule.warn_km))
        shares.append(remaining_km / rule.interval_km)
    if rule.interval_months is not None:
        next_due_date = add_months(last_service_date, rule.interval_months)
        remaining_days = (next_due_date - today).days
        statuses.append(_status(remaining_days, rule.warn_days))
        shares.append(remaining_days / (next_due_date - last_service_date).days)
    return RuleEvaluation(
        rule_code=rule.code,
        rule_name=rule.name,
        status=min(statuses, key=_SEVERITY.__getitem__),
        last_service_km=None if rule.interval_km is None else last_service_km,
        last_service_date=last_service_date,
        next_due_km=next_due_km,
        next_due_date=next_due_date,
        remaining_km=remaining_km,
        remaining_days=remaining_days,
        share_left=min(shares),
    )


def _status(remaining: int, warn: int | None) -> EvaluationStatus:
    if remaining <= 0:
        return EvaluationStatus.DUE
    if warn is not None and remaining <= warn:
        return EvaluationStatus.DUE_SOON
    return EvaluationStatus.OK


def by_criticality(evaluations: Iterable[RuleEvaluation]) -> list[RuleEvaluation]:
    """Worst status first, then the smallest share of the interval left, then the fewest days."""

    def key(item: RuleEvaluation) -> tuple[int, float, float, str]:
        days = float("inf") if item.remaining_days is None else item.remaining_days
        return _SEVERITY[item.status], item.share_left, days, item.rule_code

    return sorted(evaluations, key=key)


def summarize(evaluations: Iterable[RuleEvaluation]) -> MaintenanceSummary:
    """The most critical rule."""
    ordered = by_criticality(evaluations)
    if not ordered:
        return MaintenanceSummary(overall_status=EvaluationStatus.OK.value)
    worst = ordered[0]
    return MaintenanceSummary(
        overall_status=worst.status.value,
        next_rule_code=worst.rule_code,
        remaining_km=worst.remaining_km,
        remaining_days=worst.remaining_days,
    )


@dataclass(frozen=True)
class VehicleMaintenanceStatus:
    vehicle_id: UUID
    plate: str
    odometer_km: int
    overall_status: EvaluationStatus
    evaluations: list[RuleEvaluation]  # most critical first
