"""US-29 · POST /api/v1/fuel-receipts (docs/test_plans_and_coverage.md TC-FUEL-01 – TC-FUEL-04).

These tests run the real route, validation and error handlers. The database and the vehicle
module are replaced through FastAPI dependency overrides, so no PostgreSQL is needed:
- `FakeFuelReceiptRepository` keeps saved receipts in a list.
- `FAKE_VEHICLES` stands in for the vehicle module (its facade is tested at the end of this file).
The same scenarios run against PostgreSQL once the Testcontainers setup is in CI (test plan §4).
"""

from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.modules.fuel import router as fuel_router
from app.modules.fuel.service import UserInfo, VehicleFuelInfo
from app.modules.identity.api import UserDTO
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.security import Role, issue_token
from tests.fuel.fakes import FakeFuelReceiptRepository

URL = "/api/v1/fuel-receipts"

VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000102")
FAKE_VEHICLES = {
    VEHICLE_ID: VehicleFuelInfo(
        id=VEHICLE_ID, plate="06 FS 102", tank_capacity_liters=Decimal("90"), odometer_km=59_450
    ),
}
DRIVER_ID = uuid4()


@pytest.fixture
def repo():
    return FakeFuelReceiptRepository()


@pytest.fixture
def api(app, client, repo):
    app.dependency_overrides[fuel_router.get_repository] = lambda: repo
    app.dependency_overrides[fuel_router.get_reservation_check] = lambda: lambda vehicle_id, at: True
    app.dependency_overrides[fuel_router.get_vehicle_lookup] = lambda: FAKE_VEHICLES.get
    app.dependency_overrides[fuel_router.get_user_lookup] = lambda: (
        lambda user_id: UserInfo(id=user_id, full_name="Test Driver")
    )
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def auth():
    return {"Authorization": f"Bearer {issue_token(DRIVER_ID, Role.STAFF)}"}


def valid_receipt(**changes):
    body = {
        "vehicleId": str(VEHICLE_ID),
        "liters": 48.5,
        "totalPrice": 2134.0,
        "odometerKm": 59880,
        "fullTank": True,
        "station": "Konya ring road",
        "filledAt": "2026-11-13T12:10:00+03:00",
    }
    body.update(changes)
    return body


def assert_problem(response, status, code):
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == code


# ------------------------------------------------------------------ TC-FUEL-01 · valid receipt


def test_valid_receipt_is_saved_with_unit_price(api, auth, repo):
    response = api.post(URL, json=valid_receipt(), headers=auth)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["vehicleId"] == str(VEHICLE_ID)
    assert body["liters"] == 48.5
    assert body["totalPrice"] == 2134.0
    assert body["unitPrice"] == 44.0
    assert body["odometerKm"] == 59880
    assert body["fullTank"] is True
    assert body["station"] == "Konya ring road"
    assert body["reservationId"] is None
    assert body["recordedBy"] == {"id": str(DRIVER_ID), "fullName": "Test Driver"}
    assert body["anomaly"] is None  # anomaly detection comes with US-31
    UUID(body["id"])  # a real id was assigned

    assert len(repo.saved) == 1
    assert repo.saved[0].recorded_by == DRIVER_ID


def test_optional_fields_can_be_left_out(api, auth, repo):
    body = valid_receipt()
    del body["station"]

    response = api.post(URL, json=body, headers=auth)

    assert response.status_code == 201, response.text
    assert response.json()["station"] is None


# ------------------------------------------------------------------ TC-FUEL-02 · zero or negative values


@pytest.mark.parametrize(
    ("field", "value"),
    [("liters", 0), ("liters", -5), ("totalPrice", 0), ("totalPrice", -100)],
)
def test_zero_or_negative_values_are_rejected(api, auth, repo, field, value):
    response = api.post(URL, json=valid_receipt(**{field: value}), headers=auth)

    assert_problem(response, 400, "VALIDATION_ERROR")
    assert any(err["field"] == field for err in response.json()["errors"])
    assert repo.saved == []


def test_missing_required_field_is_rejected(api, auth, repo):
    body = valid_receipt()
    del body["liters"]

    response = api.post(URL, json=body, headers=auth)

    assert_problem(response, 400, "VALIDATION_ERROR")
    assert repo.saved == []


# ------------------------------------------------------------------ TC-FUEL-03 · above tank capacity


def test_litres_above_tank_capacity_are_rejected(api, auth, repo):
    response = api.post(URL, json=valid_receipt(liters=120), headers=auth)

    assert_problem(response, 422, "FUEL_EXCEEDS_TANK")
    assert repo.saved == []


# ------------------------------------------------------------------ TC-FUEL-04 · unknown vehicle


def test_receipt_for_unknown_vehicle_is_rejected(api, auth, repo):
    response = api.post(URL, json=valid_receipt(vehicleId=str(uuid4())), headers=auth)

    assert_problem(response, 404, "NOT_FOUND")
    assert repo.saved == []


# ------------------------------------------------------------------ security (openapi.yaml: bearerAuth)


def test_request_without_token_is_rejected(api, repo):
    response = api.post(URL, json=valid_receipt())

    assert_problem(response, 401, "UNAUTHORIZED")
    assert repo.saved == []


# ------------------------------------------------------------------ recordedBy from the identity module


@pytest.fixture
def api_with_identity(app, client, repo, monkeypatch):
    """Like `api`, but the user name is read through the real identity facade (monkeypatched)."""
    users = {
        DRIVER_ID: UserDTO(
            id=DRIVER_ID, email="driver@fleetsync.test", full_name="Ayşe Driver", role=Role.STAFF
        ),
    }
    monkeypatch.setattr(
        fuel_router.identity_api, "get_user_summary", lambda session, user_id: users.get(user_id)
    )
    app.dependency_overrides[fuel_router.get_session] = lambda: None
    app.dependency_overrides[fuel_router.get_repository] = lambda: repo
    app.dependency_overrides[fuel_router.get_reservation_check] = lambda: lambda vehicle_id, at: True
    app.dependency_overrides[fuel_router.get_vehicle_lookup] = lambda: FAKE_VEHICLES.get
    yield client
    app.dependency_overrides.clear()


def test_recorded_by_name_comes_from_identity(api_with_identity, auth, repo):
    response = api_with_identity.post(URL, json=valid_receipt(), headers=auth)

    assert response.status_code == 201, response.text
    assert response.json()["recordedBy"] == {"id": str(DRIVER_ID), "fullName": "Ayşe Driver"}
    assert len(repo.saved) == 1


def test_token_of_a_deleted_user_is_rejected_and_nothing_is_saved(api_with_identity, repo):
    unknown_user = {"Authorization": f"Bearer {issue_token(uuid4(), Role.STAFF)}"}

    response = api_with_identity.post(URL, json=valid_receipt(), headers=unknown_user)

    assert_problem(response, 401, "UNAUTHORIZED")
    assert repo.saved == []


# ------------------------------------------------------------------ tank capacity from the vehicle module


@pytest.fixture
def api_with_vehicle(app, client, repo, monkeypatch):
    """Like `api`, but the vehicle is read through the real vehicle facade (monkeypatched).

    The vehicle has a 60 L tank, so the old fixed 90 L stub would have accepted 80 L.
    """
    vehicle = VehicleSummaryDTO(
        id=VEHICLE_ID, plate="42 FS 060", type="SEDAN", seat_count=5, odometer_km=59_450, status="AVAILABLE"
    )
    vehicles = {VEHICLE_ID: vehicle}
    tanks = {VEHICLE_ID: Decimal("60")}
    monkeypatch.setattr(fuel_router.vehicle_api, "get_vehicle", lambda session, vid: vehicles.get(vid))
    monkeypatch.setattr(
        fuel_router.vehicle_api, "get_tank_capacity_liters", lambda session, vid: tanks.get(vid)
    )
    app.dependency_overrides[fuel_router.get_session] = lambda: None
    app.dependency_overrides[fuel_router.get_repository] = lambda: repo
    app.dependency_overrides[fuel_router.get_reservation_check] = lambda: lambda vehicle_id, at: True
    app.dependency_overrides[fuel_router.get_user_lookup] = lambda: (
        lambda user_id: UserInfo(id=user_id, full_name="Test Driver")
    )
    yield client
    app.dependency_overrides.clear()


def test_tank_capacity_comes_from_the_vehicle(api_with_vehicle, auth, repo):
    response = api_with_vehicle.post(URL, json=valid_receipt(liters=80, totalPrice=3520.0), headers=auth)

    assert_problem(response, 422, "FUEL_EXCEEDS_TANK")
    assert "42 FS 060" in response.json()["detail"]
    assert "60" in response.json()["detail"]
    assert repo.saved == []


def test_receipt_within_the_vehicle_tank_is_saved(api_with_vehicle, auth, repo):
    response = api_with_vehicle.post(URL, json=valid_receipt(liters=60, totalPrice=2640.0), headers=auth)

    assert response.status_code == 201, response.text
    assert response.json()["unitPrice"] == 44.0
    assert len(repo.saved) == 1


def test_receipt_for_a_vehicle_missing_in_the_vehicle_module_is_rejected(api_with_vehicle, auth, repo):
    response = api_with_vehicle.post(URL, json=valid_receipt(vehicleId=str(uuid4())), headers=auth)

    assert_problem(response, 404, "NOT_FOUND")
    assert repo.saved == []
