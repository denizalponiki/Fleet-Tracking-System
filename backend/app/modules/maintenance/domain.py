"""Entities, value objects and business rules of the maintenance module. Raise app.shared.problems.DomainError with an ErrorCode."""

from calendar import monthrange
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum
from uuid import UUID

from app.modules.vehicle.api import MaintenanceSummary

SAFETY_BUFFER_KM = 100  # system_vision.md section 8, trip blocking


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
    km_comes_first: bool  # the km interval has a smaller share left than the date interval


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
    km_share = days_share = float("inf")
    next_due_km = next_due_date = remaining_km = remaining_days = None
    if rule.interval_km is not None:
        next_due_km = last_service_km + rule.interval_km
        remaining_km = next_due_km - odometer_km
        statuses.append(_status(remaining_km, rule.warn_km))
        km_share = remaining_km / rule.interval_km
    if rule.interval_months is not None:
        next_due_date = add_months(last_service_date, rule.interval_months)
        remaining_days = (next_due_date - today).days
        statuses.append(_status(remaining_days, rule.warn_days))
        days_share = remaining_days / (next_due_date - last_service_date).days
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
        share_left=min(km_share, days_share),
        km_comes_first=km_share <= days_share,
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


@dataclass(frozen=True, slots=True)
class MaintenanceFinding:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class TripMaintenance:
    """US-12: `blocks` keep the vehicle out of the trip; `warnings` are shown on a vehicle that is offered."""

    blocks: tuple[MaintenanceFinding, ...] = ()
    warnings: tuple[MaintenanceFinding, ...] = ()


def assess_trip(
    evaluations: Iterable[RuleEvaluation], estimated_km: int, trip_end: datetime
) -> TripMaintenance:
    """Block the trip when a rule has less than the trip plus the buffer left, or is due before the trip ends.

    `trip_end` is in local time, because a due date starts at local midnight. Most critical rule first.
    """
    blocks: list[MaintenanceFinding] = []
    warnings: list[MaintenanceFinding] = []
    for item in by_criticality(evaluations):
        message = _blocking_message(item, estimated_km, trip_end)
        if message is not None:
            blocks.append(MaintenanceFinding("MAINTENANCE_DUE", message))
        elif item.status != EvaluationStatus.OK:
            left = f"{item.remaining_km:,} km" if item.km_comes_first else f"{item.remaining_days} days"
            warnings.append(MaintenanceFinding("MAINTENANCE_DUE_SOON", f"{item.rule_name} due in {left}."))
    return TripMaintenance(tuple(blocks), tuple(warnings))


def _blocking_message(item: RuleEvaluation, estimated_km: int, trip_end: datetime) -> str | None:
    if item.remaining_km is not None and item.remaining_km < estimated_km + SAFETY_BUFFER_KM:
        if item.remaining_km < 0:
            return f"{item.rule_name} is overdue by {-item.remaining_km:,} km."
        if item.remaining_km == 0:
            return f"{item.rule_name} is due now."
        return (
            f"{item.rule_name} due in {item.remaining_km:,} km; "
            f"the trip needs {estimated_km:,} km plus a {SAFETY_BUFFER_KM} km safety buffer."
        )
    if item.next_due_date is not None:
        due_at = datetime.combine(item.next_due_date, time.min, tzinfo=trip_end.tzinfo)
        if due_at < trip_end:
            return f"{item.rule_name} is due on {item.next_due_date.isoformat()}, before the trip ends."
    return None
