"""Reporting calendar and aggregation rules."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.shared.problems import DomainError

ISTANBUL = ZoneInfo("Europe/Istanbul")
FACTORS = {
    "GASOLINE": Decimal("2.31"),
    "DIESEL": Decimal("2.68"),
    "HYBRID": Decimal("2.31"),
    "ELECTRIC": Decimal("0"),
}
DOWN = {"IN_MAINTENANCE", "OUT_OF_SERVICE"}


def utc(value: datetime) -> datetime:
    # SQLite drops tzinfo when reading UTC fixtures.
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def bounds(first: date, last: date) -> tuple[datetime, datetime]:
    if first > last or first == date.min or last == date.max:
        raise DomainError(400, "VALIDATION_ERROR", "Invalid report period.")
    return (
        datetime.combine(first, time.min, ISTANBUL).astimezone(UTC),
        datetime.combine(last + timedelta(days=1), time.min, ISTANBUL).astimezone(UTC),
    )


def work_clock(moment: datetime) -> float:
    """Cumulative local working seconds. Differences exclude weekends and nights."""
    local = moment.astimezone(ISTANBUL)
    weeks, day = divmod(local.toordinal() - 1, 7)  # 0001-01-01 was Monday
    seconds = (weeks * 5 + min(day, 5)) * 9 * 3600
    if day < 5:
        elapsed = (local - local.replace(hour=8, minute=0, second=0, microsecond=0)).total_seconds()
        seconds += min(9 * 3600, max(0, elapsed))
    return seconds


def working_time(start, end, current_status, history, bookings):
    """Intersect the union of booked intervals with in-service time."""
    windows = []
    status = history[0][1] if history else current_status
    cursor = start
    for at, _, new in history:
        at = utc(at)
        if at >= end:
            break
        if status not in DOWN and at > cursor:
            windows.append((cursor, at))
        cursor, status = max(cursor, at), new
    if cursor < end and status not in DOWN:
        windows.append((cursor, end))

    reserved = available = 0
    ordered = sorted((utc(b.start_at), utc(b.end_at)) for b in bookings)
    index = 0
    for left, right in windows:
        available += work_clock(right) - work_clock(left)
        cursor = left
        while index < len(ordered):
            a, b = ordered[index]
            if a >= right:
                break
            lo, hi = max(a, cursor), min(b, right)
            if hi > lo:
                reserved += work_clock(hi) - work_clock(lo)
                cursor = hi
            if b > right:
                break
            index += 1
    return reserved / 3600, available / 3600


def percent(used, capacity):
    return round(100 * used / capacity, 2) if capacity else 0
