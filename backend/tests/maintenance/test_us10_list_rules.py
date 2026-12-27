"""US-10 (#95), read part: list the maintenance rules (AC1)."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance.models import MaintenanceRuleModel
from app.shared.security import Role, issue_token

URL = "/api/v1/maintenance/rules"


def _auth(role: Role = Role.MAINTENANCE_OFFICER) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


def test_default_rules_are_listed_with_their_intervals(api: TestClient, session: Session):
    """AC1."""
    res = api.get(URL, headers=_auth())

    assert res.status_code == 200
    rules = {rule["code"]: rule for rule in res.json()}
    oil_id = session.scalar(select(MaintenanceRuleModel.id).where(MaintenanceRuleModel.code == "OIL_CHANGE"))
    assert rules["OIL_CHANGE"] == {
        "id": str(oil_id),
        "code": "OIL_CHANGE",
        "name": "Periodic oil service",
        "intervalKm": 10000,
        "intervalMonths": 12,
        "warnKm": 1000,
        "warnDays": 30,
        "active": True,
    }
    assert (rules["TIRE_LIFE"]["intervalKm"], rules["TIRE_LIFE"]["intervalMonths"]) == (40000, 48)
    assert (rules["INSPECTION"]["intervalKm"], rules["INSPECTION"]["intervalMonths"]) == (None, 24)


def test_a_rule_that_is_switched_off_is_listed_as_inactive(api: TestClient, session: Session):
    rule = session.scalar(select(MaintenanceRuleModel).where(MaintenanceRuleModel.code == "TIRE_LIFE"))
    rule.active = False
    session.commit()

    rules = api.get(URL, headers=_auth()).json()

    assert {r["code"]: r["active"] for r in rules} == {
        "INSPECTION": True,
        "OIL_CHANGE": True,
        "TIRE_LIFE": False,
    }


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_list_the_rules(api: TestClient, role: Role):
    assert api.get(URL, headers=_auth(role)).status_code == 200


def test_listing_the_rules_needs_a_token(api: TestClient):
    assert api.get(URL).status_code == 401
