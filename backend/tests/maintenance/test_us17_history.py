"""US-17 (#102): maintenance history of a vehicle."""

from datetime import date
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.identity.models import UserModel
from app.shared.security import Role, issue_token


def _auth(user_id: UUID | None = None, role: Role = Role.FLEET_MANAGER) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id or uuid4(), role)}"}


def _url(vehicle_id: UUID) -> str:
    return f"/api/v1/vehicles/{vehicle_id}/maintenance-records"


def test_services_are_listed_newest_first(api: TestClient, session: Session, add_vehicle):
    """AC1. Services of other vehicles are left out."""
    officer = UserModel(
        email="officer@fleetsync.example",
        full_name="Demo Maintenance Officer",
        role="MAINTENANCE_OFFICER",
        password_hash="not-used",
    )
    session.add(officer)
    session.commit()
    plans = {"OIL_CHANGE": (0, date(2026, 1, 1)), "TIRE_LIFE": (0, date(2026, 1, 1))}
    vehicle_id = add_vehicle(5000, plate="06 FS 101", **plans)
    other_id = add_vehicle(5000, plate="06 FS 102", **plans)

    def record(vehicle: UUID, day: str, rules: list[str], **extra) -> dict:
        body = {"vehicleId": str(vehicle), "ruleCodes": rules, "odometerKm": 5000, "performedAt": day}
        res = api.post(
            "/api/v1/maintenance/records",
            json=body | extra,
            headers=_auth(officer.id, Role.MAINTENANCE_OFFICER),
        )
        assert res.status_code == 201
        return res.json()

    newest = record(vehicle_id, "2026-06-01", ["OIL_CHANGE", "TIRE_LIFE"], cost=4850.5, workshop="Campus")
    oldest = record(vehicle_id, "2026-03-01", ["OIL_CHANGE"])
    record(other_id, "2026-05-01", ["OIL_CHANGE"])

    res = api.get(_url(vehicle_id), headers=_auth())

    assert res.status_code == 200
    assert res.json() == [newest, oldest]


def test_a_vehicle_without_services_has_an_empty_history(api: TestClient, add_vehicle):
    """AC2."""
    res = api.get(_url(add_vehicle(5000)), headers=_auth())

    assert (res.status_code, res.json()) == (200, [])


def test_unknown_vehicle_is_404(api: TestClient):
    assert api.get(_url(uuid4()), headers=_auth()).status_code == 404


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_read_the_history(api: TestClient, add_vehicle, role):
    assert api.get(_url(add_vehicle(5000)), headers=_auth(role=role)).status_code == 200


def test_the_history_needs_a_token(api: TestClient, add_vehicle):
    assert api.get(_url(add_vehicle(5000))).status_code == 401
