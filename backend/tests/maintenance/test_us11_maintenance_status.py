"""US-11 (#96): remaining km and days of every rule of a vehicle. The thresholds are in test_rule_evaluation.py."""

from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance.domain import add_months
from app.modules.maintenance.models import MaintenanceRuleModel
from app.shared.security import Role, issue_token


def _auth(role: Role = Role.FLEET_MANAGER) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


def _url(vehicle_id: object) -> str:
    return f"/api/v1/vehicles/{vehicle_id}/maintenance-status"


def _today():
    return datetime.now(ZoneInfo("Europe/Istanbul")).date()


def test_status_of_every_rule(api: TestClient, add_vehicle):
    """The example of getMaintenanceStatus in docs/openapi.yaml, with dates relative to today."""
    serviced = _today() - timedelta(days=100)
    vehicle_id = add_vehicle(39900, INSPECTION=(12000, serviced), OIL_CHANGE=(30000, serviced))

    res = api.get(_url(vehicle_id), headers=_auth())

    assert res.status_code == 200
    oil_due, inspection_due = add_months(serviced, 12), add_months(serviced, 24)
    assert res.json() == {
        "vehicleId": str(vehicle_id),
        "plate": "06 FS 101",
        "odometerKm": 39900,
        "overallStatus": "DUE_SOON",
        "evaluations": [
            {
                "ruleCode": "OIL_CHANGE",
                "ruleName": "Periodic oil service",
                "lastServiceKm": 30000,
                "lastServiceDate": serviced.isoformat(),
                "nextDueKm": 40000,
                "nextDueDate": oil_due.isoformat(),
                "remainingKm": 100,
                "remainingDays": (oil_due - _today()).days,
                "status": "DUE_SOON",
            },
            {
                "ruleCode": "INSPECTION",
                "ruleName": "Periodic vehicle inspection",
                "lastServiceKm": None,
                "lastServiceDate": serviced.isoformat(),
                "nextDueKm": None,
                "nextDueDate": inspection_due.isoformat(),
                "remainingKm": None,
                "remainingDays": (inspection_due - _today()).days,
                "status": "OK",
            },
        ],
    }


def test_overdue_service_has_negative_remaining_km(api: TestClient, add_vehicle):
    vehicle_id = add_vehicle(10050, OIL_CHANGE=(0, _today()))
    body = api.get(_url(vehicle_id), headers=_auth()).json()
    assert body["overallStatus"] == "DUE"
    assert body["evaluations"][0]["remainingKm"] == -50


def test_switched_off_rule_is_not_evaluated(api: TestClient, session: Session, add_vehicle):
    vehicle_id = add_vehicle(10050, OIL_CHANGE=(0, _today()), TIRE_LIFE=(0, _today()))
    session.scalar(
        select(MaintenanceRuleModel).where(MaintenanceRuleModel.code == "OIL_CHANGE")
    ).active = False
    session.commit()
    body = api.get(_url(vehicle_id), headers=_auth()).json()
    assert [e["ruleCode"] for e in body["evaluations"]] == ["TIRE_LIFE"]
    assert body["overallStatus"] == "OK"


def test_vehicle_without_plans(api: TestClient, add_vehicle):
    body = api.get(_url(add_vehicle(10)), headers=_auth()).json()
    assert (body["overallStatus"], body["evaluations"]) == ("OK", [])


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_read_the_status(api: TestClient, add_vehicle, role: Role):
    assert api.get(_url(add_vehicle(10)), headers=_auth(role)).status_code == 200


def test_unknown_vehicle(api: TestClient):
    res = api.get(_url(uuid4()), headers=_auth())
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_without_token_returns_401(api: TestClient):
    assert api.get(_url(uuid4())).status_code == 401
