"""US-16 (#101): expected services in a date range."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.handover.models import HandoverRecordModel
from app.modules.maintenance.models import MaintenanceRuleModel
from app.modules.reservation.models import ReservationModel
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
    """A km-only rule cannot be estimated for a vehicle that was not driven."""
    rule = session.scalar(select(MaintenanceRuleModel).where(MaintenanceRuleModel.code == "TIRE_LIFE"))
    rule.interval_months = None
    session.commit()
    add_vehicle(5000, TIRE_LIFE=(1000, TODAY))

    assert _get(api, TODAY, TODAY + timedelta(days=3650)).json() == []


def _add_trip(session: Session, vehicle_id, km: int, returned_days_ago: int) -> None:
    returned = datetime.now(UTC) - timedelta(days=returned_days_ago)
    trip = ReservationModel(
        id=uuid4(),
        vehicle_id=vehicle_id,
        requester_id=uuid4(),
        destination_id=uuid4(),
        purpose="Test",
        start_at=returned - timedelta(hours=5),
        end_at=returned,
        estimated_km=km,
        seats_needed=1,
        status="COMPLETED",
    )
    session.add(trip)
    for kind, odometer_km, at in [("PICKUP", 1000, trip.start_at), ("RETURN", 1000 + km, returned)]:
        session.add(
            HandoverRecordModel(
                reservation_id=trip.id,
                type=kind,
                odometer_km=odometer_km,
                fuel_level_percent=50,
                recorded_by=uuid4(),
                recorded_at=at,
            )
        )
    session.commit()


def test_the_date_is_estimated_from_the_last_30_days(api: TestClient, session: Session, add_vehicle):
    """300 km in 30 days is 10 km a day, so the 95 km that are left last 10 days. Older trips do not count."""
    vehicle_id = add_vehicle(9905, OIL_CHANGE=(0, TODAY))
    _add_trip(session, vehicle_id, 100, returned_days_ago=2)
    _add_trip(session, vehicle_id, 200, returned_days_ago=29)
    _add_trip(session, vehicle_id, 5000, returned_days_ago=31)
    due = TODAY + timedelta(days=10)

    [entry] = _get(api, due, due).json()

    assert (entry["ruleCode"], entry["expectedKm"], entry["estimated"]) == ("OIL_CHANGE", 10000, True)
    assert _get(api, TODAY, due - timedelta(days=1)).json() == []


def test_the_due_date_counts_when_it_comes_before_the_estimate(api: TestClient, session, add_vehicle):
    vehicle_id = add_vehicle(5000, OIL_CHANGE=(0, TODAY))  # 5,000 km left at 1 km a day
    _add_trip(session, vehicle_id, 30, returned_days_ago=2)

    [entry] = _get(api, TODAY, TODAY + timedelta(days=366)).json()

    assert entry["estimated"] is False


def test_a_service_more_than_a_century_away_is_left_out(api: TestClient, session, add_vehicle):
    rule = session.scalar(select(MaintenanceRuleModel).where(MaintenanceRuleModel.code == "TIRE_LIFE"))
    rule.interval_months = None
    session.commit()
    _add_trip(session, add_vehicle(0, TIRE_LIFE=(0, TODAY)), 1, returned_days_ago=2)

    res = _get(api, TODAY, date(9999, 12, 31))

    assert (res.status_code, res.json()) == (200, [])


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
