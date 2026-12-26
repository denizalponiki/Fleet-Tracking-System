"""US-29 – US-31 · the fuel routes with the real repository, vehicle facade and reservation facade.

Runs the whole application on an in-memory database (as test_handover_integration.py does), so the
SQL queries of the fuel module and the calls to the other modules are tested together.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.fuel.models import FuelAnomaly, FuelReceipt
from app.modules.identity.models import UserModel
from app.modules.maintenance.models import MaintenanceRuleModel
from app.modules.reservation.models import LocationModel, ReservationModel
from app.shared.db import Base, get_session
from app.shared.security import Role, hash_password, issue_token

DRIVER_ID = UUID("5a8c3e10-0000-4000-8000-000000000001")
KONYA_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")
START = datetime(2026, 12, 14, 6, 0, tzinfo=UTC)  # 09:00 in Istanbul
DRIVER = {"Authorization": f"Bearer {issue_token(DRIVER_ID, Role.STAFF)}"}
MANAGER = {"Authorization": f"Bearer {issue_token(uuid4(), Role.FLEET_MANAGER)}"}
PERIOD = {"from": "2026-12-01", "to": "2026-12-31"}


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        session.add_all(
            [
                UserModel(
                    id=DRIVER_ID,
                    email="elif.demir@campus.edu.tr",
                    full_name="Elif Demir",
                    role=Role.STAFF.value,
                    password_hash=hash_password("demo1234"),
                ),
                LocationModel(id=KONYA_ID, name="Konya Campus", city="Konya", distance_km_from_base=200),
                MaintenanceRuleModel(
                    code="OIL_CHANGE",
                    name="Oil change",
                    interval_km=10000,
                    interval_months=12,
                    warn_km=1000,
                    warn_days=30,
                ),
            ]
        )
        session.commit()
        yield session
    engine.dispose()


@pytest.fixture
def api(session: Session):
    def _session():
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise

    app = create_app()
    app.dependency_overrides[get_session] = _session
    return TestClient(app)


@pytest.fixture
def vehicle_id(api: TestClient, session: Session) -> UUID:
    """06 FS 102 at 59,450 km with a 90 L tank, reserved on 14 Dec 2026 from 09:00 to 19:00 (Istanbul)."""
    response = api.post(
        "/api/v1/vehicles",
        json={
            "plate": "06 FS 102",
            "type": "MINIBUS",
            "seatCount": 14,
            "fuelType": "DIESEL",
            "tankCapacityLiters": 90,
            "requiredLicenseClass": "D1",
            "odometerKm": 59450,
        },
        headers=MANAGER,
    )
    assert response.status_code == 201, response.text
    vehicle_id = UUID(response.json()["id"])
    session.add(
        ReservationModel(
            id=uuid4(),
            vehicle_id=vehicle_id,
            requester_id=DRIVER_ID,
            destination_id=KONYA_ID,
            purpose="Field trip",
            start_at=START,
            end_at=START + timedelta(hours=10),
            estimated_km=400,
            seats_needed=7,
            allow_ride_sharing=True,
            status="COMPLETED",
            created_at=START - timedelta(days=1),
        )
    )
    session.commit()
    return vehicle_id


def receipt(
    vehicle_id: UUID, km: int, liters: float, filled_at: str, *, full: bool = True, price: float | None = None
):
    return {
        "vehicleId": str(vehicle_id),
        "liters": liters,
        "totalPrice": price if price is not None else round(liters * 44, 2),
        "odometerKm": km,
        "fullTank": full,
        "filledAt": filled_at,
    }


def test_receipt_inside_the_reservation_is_saved_without_anomaly(api, session, vehicle_id):
    response = api.post(
        "/api/v1/fuel-receipts",
        json=receipt(vehicle_id, 59_880, 48.5, "2026-12-14T12:10:00+03:00", price=2134),
        headers=DRIVER,
    )

    assert response.status_code == 201, response.text
    assert response.json()["anomaly"] is None
    assert response.json()["recordedBy"]["fullName"] == "Elif Demir"
    assert session.scalars(select(FuelAnomaly)).all() == []


def test_receipt_outside_the_reservation_is_saved_and_listed_as_anomaly(api, session, vehicle_id):
    response = api.post(
        "/api/v1/fuel-receipts",
        json=receipt(vehicle_id, 59_880, 48.5, "2026-12-15T12:10:00+03:00"),
        headers=DRIVER,
    )

    assert response.status_code == 201, response.text
    assert response.json()["anomaly"]["type"] == "OUTSIDE_RESERVATION"
    assert len(session.scalars(select(FuelReceipt)).all()) == 1

    anomalies = api.get("/api/v1/fuel/anomalies", params=PERIOD, headers=MANAGER).json()
    assert [(a["plate"], a["type"]) for a in anomalies] == [("06 FS 102", "OUTSIDE_RESERVATION")]
    one = api.get(
        "/api/v1/fuel/anomalies", params={**PERIOD, "vehicleId": str(vehicle_id)}, headers=MANAGER
    ).json()
    assert len(one) == 1


def test_duplicate_and_lower_mileage_are_rejected_by_the_real_queries(api, session, vehicle_id):
    first = receipt(vehicle_id, 59_880, 48.5, "2026-12-14T12:10:00+03:00", price=2134)
    assert api.post("/api/v1/fuel-receipts", json=first, headers=DRIVER).status_code == 201

    assert (
        api.post("/api/v1/fuel-receipts", json=first, headers=DRIVER).json()["code"]
        == "DUPLICATE_FUEL_RECEIPT"
    )
    below_vehicle = receipt(vehicle_id, 1, 30, "2026-12-14T13:00:00+03:00")
    assert (
        api.post("/api/v1/fuel-receipts", json=below_vehicle, headers=DRIVER).json()["code"]
        == "ODOMETER_DECREASED"
    )
    below_receipt = receipt(vehicle_id, 59_700, 30, "2026-12-14T13:00:00+03:00")
    response = api.post("/api/v1/fuel-receipts", json=below_receipt, headers=DRIVER)
    assert (
        response.json()["detail"]
        == "The receipt mileage (59,700 km) is lower than the previous receipt (59,880 km)."
    )
    assert len(session.scalars(select(FuelReceipt)).all()) == 1


def test_history_and_consumption_of_the_vehicle(api, vehicle_id):
    for km, liters, hour in [(59_500, 30, "10"), (59_800, 12, "12"), (60_000, 28, "15")]:
        body = receipt(vehicle_id, km, liters, f"2026-12-14T{hour}:00:00+03:00", full=km != 59_800)
        assert api.post("/api/v1/fuel-receipts", json=body, headers=DRIVER).status_code == 201

    rows = api.get(f"/api/v1/vehicles/{vehicle_id}/fuel-receipts", params=PERIOD, headers=MANAGER).json()
    assert [r["odometerKm"] for r in rows] == [60_000, 59_800, 59_500]

    summary = api.get(f"/api/v1/vehicles/{vehicle_id}/consumption", headers=MANAGER).json()
    assert summary["segments"] == [
        {"fromKm": 59_500, "toKm": 60_000, "liters": 40.0, "lPer100Km": 8.0, "anomalous": False}
    ]
    assert summary["averageLPer100Km"] == 8.0
    assert summary["baselineLPer100Km"] is None


def test_a_deleted_recorder_does_not_hide_the_receipt(api, session, vehicle_id):
    body = receipt(vehicle_id, 59_880, 48.5, "2026-12-14T12:10:00+03:00")
    assert api.post("/api/v1/fuel-receipts", json=body, headers=DRIVER).status_code == 201
    session.delete(session.get(UserModel, DRIVER_ID))
    session.commit()

    rows = api.get(f"/api/v1/vehicles/{vehicle_id}/fuel-receipts", params=PERIOD, headers=MANAGER).json()
    assert rows[0]["recordedBy"]["fullName"] == "Unknown user"
