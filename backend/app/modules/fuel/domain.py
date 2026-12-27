"""Entities, value objects and business rules of the fuel module. Raise app.shared.problems.DomainError with an ErrorCode."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from app.shared.problems import DomainError

_CENTS = Decimal("0.01")


def unit_price(liters: Decimal, total_price: Decimal) -> Decimal:
    """TRY per litre, rounded half up to 2 decimals (US-29 AC1)."""
    return (total_price / liters).quantize(_CENTS, rounding=ROUND_HALF_UP)


def _litres(value: Decimal) -> str:
    """60.00 -> "60", 120.0 -> "120", 62.50 -> "62.5": the message is shown to users as it is."""
    return f"{value.normalize():f}"


def check_tank_capacity(liters: Decimal, tank_capacity_liters: Decimal, plate: str) -> None:
    """A receipt cannot hold more fuel than the tank (US-29 AC3, REQ-FUE-01)."""
    if liters > tank_capacity_liters:
        raise DomainError(
            422,
            "FUEL_EXCEEDS_TANK",
            f"The tank of {plate} holds {_litres(tank_capacity_liters)} L; the receipt shows {_litres(liters)} L.",
        )


# Largest accepted jump over the last known mileage, as in handover (#375) and maintenance (#378).
# A bigger jump is a typing error (9,999,999 for 59,999) and must be stopped: once saved, every
# correct receipt of the vehicle would be refused as lower than the previous one.
MAX_ODOMETER_STEP_KM = 10_000


def check_odometer(odometer_km: int, vehicle_km: int, last_receipt_km: int | None) -> None:
    """Mileage never goes backwards and never jumps by more than 10,000 km (REQ-FUE-01, srs.md "Odometer Integrity").

    The receipt cannot show less than the vehicle's recorded mileage or less than the vehicle's
    latest receipt (422 ODOMETER_DECREASED). Equal mileage is allowed (a second fill at the same stop).
    It cannot be more than 10,000 km above the higher of the two either (400 VALIDATION_ERROR on odometerKm).
    """
    if last_receipt_km is not None and odometer_km < last_receipt_km and last_receipt_km >= vehicle_km:
        raise DomainError(
            422,
            "ODOMETER_DECREASED",
            f"The receipt mileage ({odometer_km:,} km) is lower than the previous receipt ({last_receipt_km:,} km).",
        )
    if odometer_km < vehicle_km:
        raise DomainError(
            422,
            "ODOMETER_DECREASED",
            f"The receipt mileage ({odometer_km:,} km) cannot be lower than the vehicle's recorded mileage "
            f"({vehicle_km:,} km).",
        )
    reference_km, reference_label = vehicle_km, "the vehicle's recorded mileage"
    if last_receipt_km is not None and last_receipt_km > vehicle_km:
        reference_km, reference_label = last_receipt_km, "the previous receipt"
    step_km = odometer_km - reference_km
    if step_km > MAX_ODOMETER_STEP_KM:
        message = (
            f"The receipt mileage ({odometer_km:,} km) is {step_km:,} km above {reference_label} "
            f"({reference_km:,} km); at most {MAX_ODOMETER_STEP_KM:,} km is accepted. Check the reading."
        )
        raise DomainError(
            400, "VALIDATION_ERROR", message, errors=[{"field": "odometerKm", "message": message}]
        )


# ------------------------------------------------------------------ consumption (US-30, US-31)

SPIKE_THRESHOLD = Decimal("1.25")  # more than 25% above the baseline is a spike (F5)
MIN_BASELINE_INTERVALS = 3  # the baseline is used only after 3 completed intervals (REQ-FUE-02)
# The fuel_anomaly columns are numeric(6,2). A larger value (a full tank a few km after the last one)
# is stored as this ceiling, so the receipt is still saved and the spike is still flagged.
MAX_STORED_VALUE = Decimal("9999.99")


@dataclass(frozen=True)
class Fill:
    """One receipt, as the consumption rules see it."""

    receipt_id: UUID
    odometer_km: int
    liters: Decimal
    full_tank: bool


@dataclass(frozen=True)
class Interval:
    """The fuel used between two consecutive full tanks; partial fills join the next full tank."""

    end_receipt_id: UUID
    from_km: int
    to_km: int
    liters: Decimal

    @property
    def km(self) -> int:
        return self.to_km - self.from_km

    @property
    def l_per_100km(self) -> Decimal:
        return self.liters * 100 / self.km


def intervals(fills: Iterable[Fill]) -> list[Interval]:
    """Completed full-tank intervals, in mileage order (TC-FUEL-05, TC-FUEL-14).

    Fills before the first full tank have no starting point and are ignored. Two full tanks at the
    same mileage close no interval: the second one is a top-up and starts the next interval again.
    """
    result: list[Interval] = []
    start_km: int | None = None
    pending = Decimal(0)
    for fill in sorted(fills, key=lambda f: f.odometer_km):
        if start_km is None:
            if fill.full_tank:
                start_km = fill.odometer_km
            continue
        pending += fill.liters
        if not fill.full_tank:
            continue
        if fill.odometer_km > start_km:
            result.append(Interval(fill.receipt_id, start_km, fill.odometer_km, pending))
        start_km = fill.odometer_km
        pending = Decimal(0)
    return result


def baseline(completed: Iterable[Interval], spikes: set[UUID]) -> Decimal | None:
    """All-time average of the completed intervals, without the ones flagged as spikes (TC-FUEL-12, -13).

    None until at least 3 unflagged intervals exist (TC-FUEL-10).
    """
    values = [i.l_per_100km for i in completed if i.end_receipt_id not in spikes]
    if len(values) < MIN_BASELINE_INTERVALS:
        return None
    return sum(values, Decimal(0)) / len(values)


@dataclass(frozen=True)
class Spike:
    measured: Decimal
    baseline: Decimal
    deviation_percent: Decimal


def detect_spike(latest: Interval, earlier: Iterable[Interval], spikes: set[UUID]) -> Spike | None:
    """CONSUMPTION_SPIKE when the latest interval is more than 25% above the baseline (US-31 AC1, AC2, AC5)."""
    base = baseline(earlier, spikes)
    measured = latest.l_per_100km
    if base is None or measured <= base * SPIKE_THRESHOLD:
        return None
    return Spike(
        measured=_stored(measured),
        baseline=_stored(base),
        deviation_percent=_stored((measured - base) * 100 / base),
    )


def _stored(value: Decimal) -> Decimal:
    return min(round2(value), MAX_STORED_VALUE)


def round2(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


# ------------------------------------------------------------------ list periods (NFR-PERF-02)

DEFAULT_PERIOD_DAYS = 92
MAX_PERIOD_DAYS = 366


def resolve_period(start: date | None, end: date | None, today: date) -> tuple[date, date]:
    """`from`/`to` of a list: the last 92 days by default, at most 366 days (openapi ListFromDate)."""
    end = end or today
    start = start or end - timedelta(days=DEFAULT_PERIOD_DAYS)
    if end < start:
        raise DomainError(400, "VALIDATION_ERROR", "`to` cannot be before `from`.")
    if (end - start).days > MAX_PERIOD_DAYS:
        raise DomainError(400, "VALIDATION_ERROR", f"The period can be at most {MAX_PERIOD_DAYS} days.")
    return start, end
