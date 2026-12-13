"""US-16 (#101): expected services in a date range."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance.models import MaintenanceRuleModel
from app.shared.security import Role, issue_token

URL = "/api/v1/maintenance/calendar"
TODAY = datetime.now(UTC).astimezone(ZoneInfo("Europe/Istanbul")).date()


def _auth(role: Role = Role.MAINTENANCE_OFFICER) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


def _get(api: TestClient, start: date, end: date):
    return api.get(URL, params={"from": str(start), "to": str(end)}, headers=_auth())


def test_services_expected_in_the_month_are_listed_by_date(api: TestClient, add_vehicle):
    """AC1. Both days of the range are included."""
    first = add_vehicle(5000, plate="06 FS 101", OIL_CHANGE=(1000, date(2029, 3, 31)))
    second = add_vehicle(5000, plate="06 FS 102", INSPECTION=(1000, date(2028, 3, 1)))
    add_vehicle(5000, plate="06 FS 103", OIL_CHANGE=(1000, date(2029, 4, 1)))

    res = _get(api, date(2030, 3, 1), date(2030, 3, 31))

    assert res.status_code == 200
    assert res.json() == [
        {
            "vehicleId": str(second),
            "plate": "06 FS 102",
            "ruleCode": "INSPECTION",
            "expectedDate": "2030-03-01",
            "expectedKm": None,
            "estimated": False,
            "status": "OK",
        },
        {
            "vehicleId": str(first),
            "plate": "06 FS 101",
            "ruleCode": "OIL_CHANGE",
            "expectedDate": "2030-03-31",
            "expectedKm": 11000,
            "estimated": False,
            "status": "OK",
        },
    ]


def test_a_service_whose_km_interval_is_used_up_is_listed_today(api: TestClient, add_vehicle):
    """The demo vehicle after its return: 60,020 km, oil service due at 60,000 km."""
    add_vehicle(60020, plate="06 FS 102", OIL_CHANGE=(50000, TODAY))

    entries = _get(api, TODAY, TODAY).json()

    assert [(e["plate"], e["ruleCode"], e["expectedDate"], e["status"]) for e in entries] == [
        ("06 FS 102", "OIL_CHANGE", str(TODAY), "DUE")
    ]


def test_a_service_that_is_overdue_by_date_keeps_its_date(api: TestClient, add_vehicle):
    last = TODAY - timedelta(days=800)
    add_vehicle(60020, OIL_CHANGE=(50000, last))

    assert _get(api, TODAY, TODAY).json() == []
    entries = _get(api, last, TODAY - timedelta(days=1)).json()
    assert [e["status"] for e in entries] == ["DUE"]


def test_a_rule_without_a_known_date_is_left_out(api: TestClient, session: Session, add_vehicle):
    """A km-only rule needs the average daily mileage, which is not stored yet."""
    rule = session.scalar(select(MaintenanceRuleModel).where(MaintenanceRuleModel.code == "TIRE_LIFE"))
    rule.interval_months = None
    session.commit()
    add_vehicle(5000, TIRE_LIFE=(1000, TODAY))

    assert _get(api, TODAY, TODAY + timedelta(days=3650)).json() == []


def test_a_start_date_after_the_end_date_is_rejected(api: TestClient):
    """AC2."""
    res = _get(api, date(2026, 12, 31), date(2026, 12, 1))

    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("params", [{}, {"from": "2026-12-01"}, {"from": "2026-12-01", "to": "soon"}])
def test_both_dates_are_required(api: TestClient, params: dict[str, str]):
    assert api.get(URL, params=params, headers=_auth()).status_code == 400


def test_the_calendar_needs_a_token(api: TestClient):
    assert api.get(URL, params={"from": "2026-12-01", "to": "2026-12-31"}).status_code == 401
