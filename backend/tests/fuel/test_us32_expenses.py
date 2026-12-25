"""US-32 · Record and list non-fuel trip expenses, and verify inclusion in vehicle cost reports (#82, #220-#222)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.identity.models import UserModel
from app.modules.reservation.models import LocationModel, ReservationModel
from app.modules.vehicle.models import VehicleModel
from app.shared.db import Base, get_session
from app.shared.security import Role, hash_password, issue_token

DRIVER_ID = UUID("5a8c3e10-0000-4000-8000-000000000001")
MANAGER_ID = UUID("5a8c3e10-0000-4000-8000-000000000002")
VEHICLE_1 = UUID("0b6f1c2a-0000-4000-8000-000000000101")
VEHICLE_2 = UUID("0b6f1c2a-0000-4000-8000-000000000102")
KONYA_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")
RESERVATION_ID = UUID("3f6a0000-0000-4000-8000-0000000000a1")

DRIVER = {"Authorization": f"Bearer {issue_token(DRIVER_ID, Role.STAFF)}"}
MANAGER = {"Authorization": f"Bearer {issue_token(MANAGER_ID, Role.FLEET_MANAGER)}"}
URL = "/api/v1/expenses"


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        now = datetime.now(UTC)
        session.add_all(
            [
                UserModel(
                    id=DRIVER_ID,
                    email="elif.demir@campus.edu.tr",
                    full_name="Elif Demir",
                    role=Role.STAFF.value,
                    password_hash=hash_password("demo1234"),
                ),
                UserModel(
                    id=MANAGER_ID,
                    email="mgr@campus.edu.tr",
                    full_name="Fleet Manager",
                    role=Role.FLEET_MANAGER.value,
                    password_hash=hash_password("demo1234"),
                ),
                VehicleModel(
                    id=VEHICLE_1,
                    plate="06 FS 101",
                    vehicle_type="SEDAN",
                    seat_count=5,
                    fuel_type="DIESEL",
                    tank_capacity_liters=60,
                    required_license_class="B",
                    odometer_km=50000,
                    status="AVAILABLE",
                    created_at=now - timedelta(days=30),
                ),
                VehicleModel(
                    id=VEHICLE_2,
                    plate="06 FS 102",
                    vehicle_type="MINIBUS",
                    seat_count=9,
                    fuel_type="DIESEL",
                    tank_capacity_liters=90,
                    required_license_class="D1",
                    odometer_km=59450,
                    status="AVAILABLE",
                    created_at=now - timedelta(days=30),
                ),
                LocationModel(id=KONYA_ID, name="Konya Campus", city="Konya", distance_km_from_base=200),
                ReservationModel(
                    id=RESERVATION_ID,
                    vehicle_id=VEHICLE_1,
                    requester_id=DRIVER_ID,
                    destination_id=KONYA_ID,
                    purpose="Field trip",
                    start_at=now - timedelta(hours=2),
                    end_at=now + timedelta(hours=4),
                    estimated_km=400,
                    seats_needed=3,
                    allow_ride_sharing=True,
                    status="ACTIVE",
                    created_at=now - timedelta(days=1),
                ),
            ]
        )
        session.commit()
        yield session
    engine.dispose()


@pytest.fixture
def client(db_session: Session):
    app = create_app()

    def _override():
        try:
            yield db_session
            db_session.commit()
        except Exception:
            db_session.rollback()
            raise

    app.dependency_overrides[get_session] = _override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _payload(**changes):
    body = {
        "vehicleId": str(VEHICLE_1),
        "reservationId": str(RESERVATION_ID),
        "category": "TOLL",
        "amount": 125.50,
        "spentAt": "2026-12-21T10:30:00+03:00",
        "description": "Ankara-Konya highway toll",
    }
    body.update(changes)
    return body


# ------------------------------------------------------------------ AC1 · valid expense & vehicle cost


@pytest.mark.parametrize("category", ["TOLL", "PARKING", "CAR_WASH", "BRIDGE", "OTHER"])
def test_ac1_valid_expense_is_saved_for_every_category(client: TestClient, category: str) -> None:
    response = client.post(URL, json=_payload(category=category, amount=49.5), headers=DRIVER)

    assert response.status_code == 201, response.text
    body = response.json()
    UUID(body["id"])
    assert body["vehicleId"] == str(VEHICLE_1)
    assert body["reservationId"] == str(RESERVATION_ID)
    assert body["category"] == category
    assert body["amount"] == 49.5
    assert body["description"] == "Ankara-Konya highway toll"
    assert body["recordedBy"] == {"id": str(DRIVER_ID), "fullName": "Elif Demir"}


def test_optional_fields_can_be_omitted(client: TestClient) -> None:
    body = _payload()
    del body["reservationId"]
    del body["description"]
    response = client.post(URL, json=body, headers=DRIVER)

    assert response.status_code == 201, response.text
    saved = response.json()
    assert saved["reservationId"] is None
    assert saved["description"] is None


def test_ac1_saved_expense_appears_in_cost_and_summary_reports(client: TestClient) -> None:
    first = client.post(
        URL,
        json=_payload(category="TOLL", amount=85.5, spentAt="2026-12-21T10:00:00+03:00"),
        headers=DRIVER,
    )
    second = client.post(
        URL,
        json=_payload(category="PARKING", amount=64.5, spentAt="2026-12-21T14:00:00+03:00"),
        headers=DRIVER,
    )
    assert first.status_code == 201
    assert second.status_code == 201

    cost = client.get(
        "/api/v1/reports/cost",
        params={"from": "2026-12-21", "to": "2026-12-21", "vehicleId": str(VEHICLE_1)},
        headers=MANAGER,
    )
    assert cost.status_code == 200, cost.text
    item = cost.json()["items"][0]
    assert item["expenseCost"] == 150.0
    assert item["totalCost"] == 150.0

    summary = client.get(
        "/api/v1/reports/summary",
        params={"from": "2026-12-21", "to": "2026-12-21"},
        headers=MANAGER,
    )
    assert summary.status_code == 200, summary.text
    assert summary.json()["totalCost"] == 150.0


# ------------------------------------------------------------------ AC2 · validation & error paths


@pytest.mark.parametrize("amount", [0, 0.001, -0.01, -250, 10_000_000_000])
def test_ac2_out_of_range_amount_returns_400_validation_error(client: TestClient, amount: float) -> None:
    response = client.post(URL, json=_payload(amount=amount), headers=DRIVER)
    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_future_spent_at_returns_400_validation_error_on_spent_at(client: TestClient) -> None:
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    response = client.post(URL, json=_payload(spentAt=tomorrow), headers=DRIVER)
    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert any(err["field"] == "spentAt" for err in body["errors"])


def test_invalid_category_naive_datetime_and_long_description_return_400(client: TestClient) -> None:
    assert client.post(URL, json=_payload(category="MEAL"), headers=DRIVER).status_code == 400
    assert client.post(URL, json=_payload(spentAt="2026-12-21T10:00:00"), headers=DRIVER).status_code == 400
    assert client.post(URL, json=_payload(description="x" * 301), headers=DRIVER).status_code == 400


def test_missing_vehicle_or_reservation_returns_404_and_unauthenticated_returns_401(client: TestClient) -> None:
    assert client.post(URL, json=_payload()).status_code == 401
    assert client.post(URL, json=_payload(vehicleId=str(uuid4())), headers=DRIVER).status_code == 404
    assert client.post(URL, json=_payload(reservationId=str(uuid4())), headers=DRIVER).status_code == 404


# ------------------------------------------------------------------ GET /expenses · filters & period


def test_list_expenses_filters_by_category_vehicle_and_period_newest_first(client: TestClient) -> None:
    client.post(
        URL,
        json=_payload(vehicleId=str(VEHICLE_1), category="TOLL", amount=50, spentAt="2026-12-20T09:00:00+03:00"),
        headers=DRIVER,
    )
    client.post(
        URL,
        json=_payload(
            vehicleId=str(VEHICLE_1), category="CAR_WASH", amount=200, spentAt="2026-12-21T12:00:00+03:00"
        ),
        headers=DRIVER,
    )
    client.post(
        URL,
        json=_payload(
            vehicleId=str(VEHICLE_2),
            reservationId=None,
            category="TOLL",
            amount=75,
            spentAt="2026-12-22T15:00:00+03:00",
        ),
        headers=DRIVER,
    )

    all_rows = client.get(URL, params={"from": "2026-12-20", "to": "2026-12-22"}, headers=DRIVER)
    assert all_rows.status_code == 200
    assert [row["amount"] for row in all_rows.json()] == [75.0, 200.0, 50.0]

    tolls = client.get(
        URL, params={"from": "2026-12-20", "to": "2026-12-22", "category": "TOLL"}, headers=DRIVER
    )
    assert tolls.status_code == 200
    assert [row["amount"] for row in tolls.json()] == [75.0, 50.0]

    vehicle1_tolls = client.get(
        URL,
        params={"from": "2026-12-20", "to": "2026-12-22", "vehicleId": str(VEHICLE_1), "category": "TOLL"},
        headers=DRIVER,
    )
    assert vehicle1_tolls.status_code == 200
    assert [row["amount"] for row in vehicle1_tolls.json()] == [50.0]


def test_list_expenses_default_period_and_invalid_period_and_auth(client: TestClient) -> None:
    assert client.get(URL).status_code == 401

    recent_iso = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    created = client.post(URL, json=_payload(spentAt=recent_iso, amount=33.0), headers=DRIVER)
    assert created.status_code == 201

    default_list = client.get(URL, headers=DRIVER)
    assert default_list.status_code == 200
    assert len(default_list.json()) == 1
    assert default_list.json()[0]["amount"] == 33.0

    reversed_period = client.get(URL, params={"from": "2026-12-22", "to": "2026-12-20"}, headers=DRIVER)
    assert reversed_period.status_code == 400
    assert reversed_period.json()["code"] == "VALIDATION_ERROR"

    too_long = client.get(URL, params={"from": "2025-01-01", "to": "2026-12-24"}, headers=DRIVER)
    assert too_long.status_code == 400
    assert too_long.json()["code"] == "VALIDATION_ERROR"
