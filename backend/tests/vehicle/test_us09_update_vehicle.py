"""US-09 (#94): edit vehicle details and change the status manually. TC-MNT-10."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.vehicle.models import VehicleModel, VehicleStatusChangeModel
from app.shared.security import Role, issue_token

URL = "/api/v1/vehicles"
MANUAL = {
    ("AVAILABLE", "IN_MAINTENANCE"),
    ("AVAILABLE", "OUT_OF_SERVICE"),
    ("OUT_OF_SERVICE", "IN_MAINTENANCE"),
}
STATUSES = ["AVAILABLE", "IN_USE", "IN_MAINTENANCE", "OUT_OF_SERVICE"]


def _auth(role: Role = Role.FLEET_MANAGER, user_id: UUID | None = None) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id or uuid4(), role)}"}


@pytest.fixture
def vehicle(api: TestClient) -> dict:
    body = {
        "plate": "06 FS 101",
        "brandModel": "Ford Transit",
        "type": "MINIBUS",
        "seatCount": 9,
        "fuelType": "DIESEL",
        "tankCapacityLiters": 90,
        "requiredLicenseClass": "B",
        "odometerKm": 1000,
    }
    res = api.post(URL, json=body, headers=_auth())
    assert res.status_code == 201
    return res.json()


def _set_status(session: Session, vehicle_id: str, status: str) -> None:
    session.get(VehicleModel, UUID(vehicle_id)).status = status
    session.commit()


def _post_status(api: TestClient, vehicle_id: str, status: str, headers: dict | None = None):
    body = {"status": status, "reason": "Cracked windscreen"}
    return api.post(f"{URL}/{vehicle_id}/status", json=body, headers=headers or _auth())


def test_only_the_sent_fields_change(api: TestClient, vehicle):
    changes = {"seatCount": 17, "tankCapacityLiters": 80.5, "requiredLicenseClass": "D1", "modelYear": 2022}

    res = api.patch(f"{URL}/{vehicle['id']}", json=changes, headers=_auth())

    assert res.status_code == 200
    assert res.json() == vehicle | changes
    assert api.get(f"{URL}/{vehicle['id']}", headers=_auth()).json() == vehicle | changes


def test_mileage_status_and_plate_cannot_be_changed_here(api: TestClient, vehicle):
    body = {"odometerKm": 5, "status": "OUT_OF_SERVICE", "plate": "06 FS 999"}

    assert api.patch(f"{URL}/{vehicle['id']}", json=body, headers=_auth()).json() == vehicle


@pytest.mark.parametrize(
    "body",
    [
        {"seatCount": 0},
        {"seatCount": None},
        {"tankCapacityLiters": 0.001},
        {"modelYear": 1989},
        {"requiredLicenseClass": "Z"},
        {"brandModel": "x" * 81},
    ],
)
def test_invalid_details_are_400(api: TestClient, vehicle, body):
    res = api.patch(f"{URL}/{vehicle['id']}", json=body, headers=_auth())

    assert (res.status_code, res.json()["code"]) == (400, "VALIDATION_ERROR")


@pytest.mark.parametrize("current", STATUSES)
@pytest.mark.parametrize("target", STATUSES)
def test_manual_status_changes(api: TestClient, session, vehicle, current, target):
    """AC1, AC2 and TC-MNT-10: every pair of statuses against state_diagrams.md §1."""
    _set_status(session, vehicle["id"], current)

    res = _post_status(api, vehicle["id"], target)

    session.expire_all()
    stored = session.get(VehicleModel, UUID(vehicle["id"])).status
    if (current, target) in MANUAL:
        assert (res.status_code, res.json()["status"], stored) == (200, target, target)
    else:
        assert (res.status_code, res.json()["code"]) == (409, "INVALID_STATUS_TRANSITION")
        assert stored == current


def test_the_change_is_recorded_with_its_reason_and_user(api: TestClient, session, vehicle):
    user_id = uuid4()

    _post_status(api, vehicle["id"], "OUT_OF_SERVICE", _auth(Role.MAINTENANCE_OFFICER, user_id))

    [change] = session.scalars(select(VehicleStatusChangeModel)).all()
    assert (change.from_status, change.to_status) == ("AVAILABLE", "OUT_OF_SERVICE")
    assert (change.reason, change.changed_by) == ("Cracked windscreen", user_id)


@pytest.mark.parametrize("body", [{"status": "OUT_OF_SERVICE"}, {"status": "BROKEN", "reason": "Test"}])
def test_invalid_status_requests_are_400(api: TestClient, vehicle, body):
    assert api.post(f"{URL}/{vehicle['id']}/status", json=body, headers=_auth()).status_code == 400


def test_unknown_vehicle_is_404(api: TestClient):
    assert api.patch(f"{URL}/{uuid4()}", json={"seatCount": 5}, headers=_auth()).status_code == 404
    assert _post_status(api, str(uuid4()), "OUT_OF_SERVICE").status_code == 404


def test_roles(api: TestClient, vehicle):
    for role in (Role.STAFF, Role.MAINTENANCE_OFFICER):
        res = api.patch(f"{URL}/{vehicle['id']}", json={"seatCount": 5}, headers=_auth(role))
        assert res.status_code == 403
    assert _post_status(api, vehicle["id"], "OUT_OF_SERVICE", _auth(Role.STAFF)).status_code == 403
