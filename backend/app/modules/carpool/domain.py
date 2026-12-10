"""Matching rule for shared rides (US-23)."""

from datetime import UTC, datetime


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def departure_diff_minutes(start_at: datetime, depart_at: datetime) -> int:
    delta = as_utc(start_at) - as_utc(depart_at)
    return int(abs(delta.total_seconds()) // 60)


def is_within_tolerance(diff_minutes: int, tolerance_minutes: int, seats_available: int, seats: int) -> bool:
    return seats_available >= seats and diff_minutes <= tolerance_minutes
