"""Entities, value objects and business rules of the maintenance module. Raise app.shared.problems.DomainError with an ErrorCode."""

from calendar import monthrange
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import StrEnum
from math import ceil
from uuid import UUID

from app.modules.vehicle.api import MaintenanceSummary
from app.shared.problems import DomainError

SAFETY_BUFFER_KM = 100  # system_vision.md section 8, trip blocking

# US-15: largest accepted jump over the recorded mileage, the same limit as at pickup and return. A bigger
# jump is a typing error, and it must be stopped because mileage can never be lowered again.
MAX_ODOMETER_STEP_KM = 10_000

MILEAGE_WINDOW_DAYS = (
    30  # US-16: days behind the average daily mileage (openapi.yaml, getMaintenanceCalendar)
)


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


def expected_date(evaluation: RuleEvaluation, today: date, recent_km: int) -> tuple[date | None, bool]:
    """US-16: the day the service is due, and whether that day comes from the mileage.

    The remaining km are spread over the average daily mileage: `recent_km` driven in the last
    MILEAGE_WINDOW_DAYS days. The earlier of that day and the due date counts. None when a km-only rule
    cannot be estimated, because the vehicle was not driven or the service is more than a century away.
    """
    due = evaluation.next_due_date
    remaining = evaluation.remaining_km
    if remaining is None:
        return due, False
    if remaining <= 0:
        by_km = today
    elif recent_km > 0 and (days := ceil(remaining * MILEAGE_WINDOW_DAYS / recent_km)) <= 36_500:
        by_km = today + timedelta(days=days)
    else:
        return due, False
    return (by_km, True) if due is None or by_km < due else (due, False)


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
class CalendarEntry:
    """An expected service of one vehicle (US-16)."""

    vehicle_id: UUID
    plate: str
    rule_code: str
    expected_date: date
    expected_km: int | None
    status: EvaluationStatus
    estimated: bool  # the date comes from the mileage, see `expected_date`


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


class AlertStatus(StrEnum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"


class AlertLevel(StrEnum):
    DUE_SOON = "DUE_SOON"
    DUE = "DUE"


@dataclass(frozen=True, slots=True)
class MaintenanceAlertDTO:
    """openapi.yaml · MaintenanceAlert."""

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


@dataclass(frozen=True, slots=True)
class TripEvaluationResult:
    """docs/domain_events.md §3: handover sets the final vehicle status from `any_rule_due`."""

    vehicle_id: UUID
    any_rule_due: bool
    alerts: tuple[MaintenanceAlertDTO, ...]  # opened or raised in this evaluation, most critical first


def alert_message(item: RuleEvaluation) -> str:
    """The text of an alert, e.g. "Periodic oil service: the 10,000 km service is due (at 60,000 km)."."""
    if item.status == EvaluationStatus.DUE:
        if item.remaining_km is not None and item.remaining_km <= 0:
            interval_km = item.next_due_km - item.last_service_km
            return f"{item.rule_name}: the {interval_km:,} km service is due (at {item.next_due_km:,} km)."
        return f"{item.rule_name}: the service was due on {item.next_due_date.isoformat()}."
    left = f"{item.remaining_km:,} km" if item.km_comes_first else f"{item.remaining_days} days"
    return f"{item.rule_name} due in {left}."


@dataclass(frozen=True, slots=True)
class NewMaintenanceRecord:
    vehicle_id: UUID
    rule_codes: tuple[str, ...]
    odometer_km: int
    performed_at: date
    cost: Decimal | None = None
    workshop: str | None = None
    notes: str | None = None


@dataclass(frozen=True, slots=True)
class MaintenanceRecordResult:
    """openapi.yaml · MaintenanceRecord."""

    id: UUID
    record: NewMaintenanceRecord
    recorded_by_id: UUID
    recorded_by_name: str
    resolved_alert_ids: tuple[UUID, ...]
    vehicle_status: str


def validation_error(field: str, message: str) -> DomainError:
    return DomainError(400, "VALIDATION_ERROR", message, errors=[{"field": field, "message": message}])
