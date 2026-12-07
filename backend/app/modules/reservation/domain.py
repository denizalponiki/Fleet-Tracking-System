"""Reservation rules. Overlap uses a half-open range so back-to-back trips are allowed (ADR-004)."""

from datetime import UTC, datetime, timedelta

from app.shared.problems import DomainError

MAX_TRIP = timedelta(days=14)


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def periods_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    """Half-open ranges [start, end). A trip that starts when another ends does not overlap."""
    start_a, end_a, start_b, end_b = as_utc(start_a), as_utc(end_a), as_utc(start_b), as_utc(end_b)
    return start_a < end_b and start_b < end_a


def validate_reservation_window(start_at: datetime, end_at: datetime) -> None:
    start_at, end_at = as_utc(start_at), as_utc(end_at)
    errors: list[dict[str, str]] = []
    if end_at <= start_at:
        errors.append({"field": "endAt", "message": "endAt must be after startAt."})
    elif end_at > start_at + MAX_TRIP:
        errors.append({"field": "endAt", "message": "endAt must be at most 14 days after startAt."})
    if errors:
        detail = f"{len(errors)} field{'s are' if len(errors) != 1 else ' is'} invalid."
        raise DomainError(400, "VALIDATION_ERROR", detail, errors=errors)
