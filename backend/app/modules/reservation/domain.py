"""Cancellation rules for a reservation (US-22)."""

from datetime import UTC, datetime

from app.shared.problems import DomainError


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def periods_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    """Half-open intervals [start, end) overlap when each starts before the other ends."""
    start_a, end_a = as_utc(start_a), as_utc(end_a)
    start_b, end_b = as_utc(start_b), as_utc(end_b)
    return start_a < end_b and start_b < end_a


def assert_cancellable(status: str) -> None:
    if status != "CONFIRMED":
        raise DomainError(
            409,
            "RESERVATION_NOT_CANCELLABLE",
            f"The vehicle has already been picked up ({status}); the reservation cannot be cancelled.",
        )
