"""Rule evaluation and the maintenance summary of a vehicle (class_diagram.md, state_diagrams.md section 3)."""

from datetime import date, timedelta

import pytest

from app.modules.maintenance.domain import Rule, add_months, evaluate, summarize

OIL = Rule(code="OIL_CHANGE", name="Oil", interval_km=10000, interval_months=12, warn_km=1000, warn_days=30)
INSPECTION = Rule(
    code="INSPECTION", name="Inspection", interval_km=None, interval_months=24, warn_km=None, warn_days=30
)
DAY = date(2026, 1, 1)


@pytest.mark.parametrize(
    ("odometer", "remaining", "status"),
    [
        (8999, 1001, "OK"),
        (9000, 1000, "DUE_SOON"),
        (9999, 1, "DUE_SOON"),
        (10000, 0, "DUE"),
        (10050, -50, "DUE"),
    ],
)
def test_km_thresholds(odometer: int, remaining: int, status: str):
    result = evaluate(OIL, last_service_km=0, last_service_date=DAY, odometer_km=odometer, today=DAY)
    assert (result.remaining_km, result.status) == (remaining, status)


@pytest.mark.parametrize(
    ("today", "remaining", "status"),
    [
        (date(2027, 12, 1), 31, "OK"),
        (date(2027, 12, 2), 30, "DUE_SOON"),
        (date(2027, 12, 31), 1, "DUE_SOON"),
        (date(2028, 1, 1), 0, "DUE"),
    ],
)
def test_day_thresholds(today: date, remaining: int, status: str):
    result = evaluate(INSPECTION, last_service_km=0, last_service_date=DAY, odometer_km=500000, today=today)
    assert (result.remaining_km, result.remaining_days, result.status) == (None, remaining, status)


@pytest.mark.parametrize(("days_left", "status"), [(61, "OK"), (60, "DUE_SOON")])
def test_tyres_are_due_soon_60_days_before(days_left: int, status: str):
    """US-11 AC4"""
    tyres = Rule(
        code="TIRE_LIFE", name="Tyre life", interval_km=40000, interval_months=48, warn_km=2000, warn_days=60
    )
    today = date(2030, 1, 1) - timedelta(days=days_left)
    assert evaluate(tyres, 0, DAY, 0, today).status == status


def test_rule_without_a_warning_threshold_goes_from_ok_to_due():
    rule = Rule(
        code="FILTER", name="Filter", interval_km=100, interval_months=None, warn_km=None, warn_days=None
    )
    assert evaluate(rule, 0, DAY, 99, DAY).status == "OK"
    assert evaluate(rule, 0, DAY, 100, DAY).status == "DUE"


@pytest.mark.parametrize(
    ("start", "months", "expected"),
    [
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2024, 2, 29), 12, date(2025, 2, 28)),
        (date(2026, 12, 8), 12, date(2027, 12, 8)),
        (date(2026, 11, 30), 1, date(2026, 12, 30)),
    ],
)
def test_add_months_stays_inside_the_month(start: date, months: int, expected: date):
    assert add_months(start, months) == expected


def test_summary_shows_the_worst_status_first():
    due_inspection = evaluate(INSPECTION, 0, DAY, 9500, date(2028, 1, 1))
    oil_soon = evaluate(OIL, 0, date(2028, 1, 1), 9500, date(2028, 1, 1))
    summary = summarize([oil_soon, due_inspection])
    assert (summary.overall_status, summary.next_rule_code) == ("DUE", "INSPECTION")


def test_summary_shows_the_rule_with_the_smallest_share_left_when_the_status_is_equal():
    inspection = evaluate(INSPECTION, 0, DAY, 8000, DAY)
    oil = evaluate(OIL, 0, DAY, 8000, DAY)
    summary = summarize([inspection, oil])
    assert (summary.overall_status, summary.next_rule_code, summary.remaining_km) == (
        "OK",
        "OIL_CHANGE",
        2000,
    )


def test_summary_without_rules_is_ok():
    summary = summarize([])
    assert (summary.overall_status, summary.next_rule_code) == ("OK", None)
