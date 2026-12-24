"""US-10 (#95): change the intervals of a maintenance rule (AC2, AC3)."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance.models import MaintenanceAlertModel, MaintenancePlanModel, MaintenanceRuleModel
from app.shared.security import Role, issue_token

URL = "/api/v1/maintenance/rules"
TODAY = datetime.now(UTC).astimezone(ZoneInfo("Europe/Istanbul")).date()


def _auth(role: Role = Role.FLEET_MANAGER) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


def _rule_id(session: Session, code: str) -> UUID:
    return session.scalar(select(MaintenanceRuleModel.id).where(MaintenanceRuleModel.code == code))


def _put(api: TestClient, rule_id: UUID, body: dict, role: Role = Role.FLEET_MANAGER):
    return api.put(f"{URL}/{rule_id}", json=body, headers=_auth(role))


def _oil(api: TestClient, vehicle_id: UUID) -> dict:
    res = api.get(f"/api/v1/vehicles/{vehicle_id}/maintenance-status", headers=_auth())
    return next(item for item in res.json()["evaluations"] if item["ruleCode"] == "OIL_CHANGE")


def test_the_new_interval_is_used_in_later_evaluations(api: TestClient, session, add_vehicle):
    """AC2. Fields that are not sent keep their values."""
    vehicle_id = add_vehicle(10500, OIL_CHANGE=(0, TODAY))
    assert _oil(api, vehicle_id)["status"] == "DUE"

    res = _put(api, _rule_id(session, "OIL_CHANGE"), {"intervalKm": 15000})

    assert res.status_code == 200
    assert (res.json()["intervalKm"], res.json()["intervalMonths"], res.json()["warnKm"]) == (15000, 12, 1000)
    oil = _oil(api, vehicle_id)
    assert (oil["nextDueKm"], oil["remainingKm"], oil["status"]) == (15000, 4500, "OK")


def test_a_shorter_interval_opens_alerts(api: TestClient, session, add_vehicle):
    """openapi.yaml: all vehicles are re-evaluated after the update."""
    vehicle_id = add_vehicle(6000, OIL_CHANGE=(0, TODAY))

    _put(api, _rule_id(session, "OIL_CHANGE"), {"intervalKm": 5000})

    [alert] = session.scalars(select(MaintenanceAlertModel)).all()
    assert (alert.vehicle_id, alert.level, alert.status) == (vehicle_id, "DUE", "OPEN")


def test_switching_a_rule_on_starts_the_missing_plans(api: TestClient, session, add_vehicle):
    rule_id = _rule_id(session, "TIRE_LIFE")
    _put(api, rule_id, {"active": False})
    planned = add_vehicle(5000, plate="06 FS 101", TIRE_LIFE=(1000, date(2026, 1, 1)))
    unplanned = add_vehicle(7000, plate="06 FS 102")

    assert _put(api, rule_id, {"active": True}).json()["active"] is True

    plans = session.scalars(select(MaintenancePlanModel).where(MaintenancePlanModel.rule_id == rule_id))
    assert {p.vehicle_id: p.last_service_km for p in plans} == {planned: 1000, unplanned: 7000}


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"intervalKm": 0}, "intervalKm"),
        ({"intervalKm": -1}, "intervalKm"),
        ({"intervalMonths": 0}, "intervalMonths"),
        ({"intervalMonths": 1201}, "intervalMonths"),
        ({"warnKm": -1}, "warnKm"),
        ({"active": None}, "active"),
        ({"intervalKm": None, "intervalMonths": None}, "intervalKm"),
    ],
)
def test_invalid_intervals_are_400(api: TestClient, session, body, field):
    """AC3."""
    res = _put(api, _rule_id(session, "OIL_CHANGE"), body)

    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"
    assert field in {error["field"] for error in res.json()["errors"]}


def test_unknown_rule_is_404(api: TestClient):
    assert _put(api, uuid4(), {"intervalKm": 15000}).status_code == 404


@pytest.mark.parametrize("role", [Role.STAFF, Role.MAINTENANCE_OFFICER])
def test_only_a_fleet_manager_can_change_a_rule(api: TestClient, session, role):
    assert _put(api, _rule_id(session, "OIL_CHANGE"), {"intervalKm": 15000}, role).status_code == 403
