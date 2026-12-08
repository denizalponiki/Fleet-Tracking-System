"""Entities, value objects and business rules of the maintenance module. Raise app.shared.problems.DomainError with an ErrorCode."""

from calendar import monthrange
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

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
    interval_km: int | None
    interval_months: int | None
    warn_km: int | None
    warn_days: int | None


@dataclass(frozen=True)
class RuleEvaluation:
    rule_code: str
    status: EvaluationStatus
    remaining_km: int | None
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
    remaining_km = remaining_days = None
    if rule.interval_km is not None:
        remaining_km = last_service_km + rule.interval_km - odometer_km
        statuses.append(_status(remaining_km, rule.warn_km))
        shares.append(remaining_km / rule.interval_km)
    if rule.interval_months is not None:
        due_date = add_months(last_service_date, rule.interval_months)
        remaining_days = (due_date - today).days
        statuses.append(_status(remaining_days, rule.warn_days))
        shares.append(remaining_days / (due_date - last_service_date).days)
    return RuleEvaluation(
        rule_code=rule.code,
        status=min(statuses, key=_SEVERITY.__getitem__),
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


def summarize(evaluations: Iterable[RuleEvaluation]) -> MaintenanceSummary:
    """The most critical rule: worst status, then the smallest share of its interval left, then the fewest days."""

    def criticality(item: RuleEvaluation) -> tuple[int, float, float, str]:
        days = float("inf") if item.remaining_days is None else item.remaining_days
        return _SEVERITY[item.status], item.share_left, days, item.rule_code

    worst = min(evaluations, key=criticality, default=None)
    if worst is None:
        return MaintenanceSummary(overall_status=EvaluationStatus.OK.value)
    return MaintenanceSummary(
        overall_status=worst.status.value,
        next_rule_code=worst.rule_code,
        remaining_km=worst.remaining_km,
        remaining_days=worst.remaining_days,
    )
