"""Pickup and return end to end through the real reservation, vehicle, identity and maintenance modules.

SQLite with every ORM table; nothing is faked except the database engine. This is demo steps 4 – 5
(docs/product_backlog.md): a 570 km trip passes the 60,000 km oil change, so the return raises the
alert and moves the vehicle to maintenance.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.handover.models import DamageReportModel, HandoverRecordModel
from app.modules.identity.models import UserModel
from app.modules.maintenance.models import MaintenanceRuleModel
from app.modules.reservation.models import LocationModel, ReservationModel
from app.modules.vehicle.models import VehicleModel, VehicleStatusChangeModel
from app.shared.db import Base, get_session
from app.shared.security import Role, hash_password, issue_token

DRIVER_ID = UUID("5a8c3e10-0000-4000-8000-000000000001")
KONYA_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")
RESERVATION_ID = UUID("3f6a0000-0000-4000-8000-0000000000a1")
START = datetime(2026, 12, 14, 8, 0, tzinfo=UTC)
ITEMS = [{"code": code, "ok": True} for code in ("TIRES", "LIGHTS", "DOCUMENTS", "CLEANLINESS")]
DRIVER = {"Authorization": f"Bearer {issue_token(DRIVER_ID, Role.STAFF)}"}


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
    """Added through POST /vehicles at 50,000 km, so the oil change plan is due at 60,000 km."""
    response = api.post(
        "/api/v1/vehicles",
        json={
            "plate": "06 FS 102",
            "type": "MINIBUS",
            "seatCount": 14,
            "fuelType": "DIESEL",
            "tankCapacityLiters": 80,
            "requiredLicenseClass": "D1",
            "odometerKm": 50000,
        },
        headers={"Authorization": f"Bearer {issue_token(uuid4(), Role.FLEET_MANAGER)}"},
    )
    assert response.status_code == 201, response.text
    vehicle_id = UUID(response.json()["id"])
    session.add(
        ReservationModel(
            id=RESERVATION_ID,
            vehicle_id=vehicle_id,
            requester_id=DRIVER_ID,
            destination_id=KONYA_ID,
            purpose="Field trip",
            start_at=START,
            end_at=START + timedelta(hours=10),
            estimated_km=400,
            seats_needed=7,
            allow_ride_sharing=True,
            status="CONFIRMED",
            created_at=START - timedelta(days=1),
        )
    )
    session.commit()
    return vehicle_id


def _pickup(api: TestClient, odometer_km: int = 59450, items=ITEMS):
    return api.post(
        f"/api/v1/reservations/{RESERVATION_ID}/pickup",
        json={"odometerKm": odometer_km, "fuelLevelPercent": 90, "items": items},
        headers=DRIVER,
    )


def _return(api: TestClient, odometer_km: int, damages=()):
    return api.post(
        f"/api/v1/reservations/{RESERVATION_ID}/return",
        json={"odometerKm": odometer_km, "fuelLevelPercent": 35, "items": ITEMS, "damages": list(damages)},
        headers=DRIVER,
    )


def _status_changes(session: Session) -> list[tuple[str, str, str]]:
    query = select(VehicleStatusChangeModel).order_by(VehicleStatusChangeModel.changed_at)
    return [(c.from_status, c.to_status, c.reason) for c in session.scalars(query)]


def test_pickup_updates_reservation_vehicle_and_history(api, session, vehicle_id):
    response = _pickup(api)

    assert response.status_code == 201, response.text
    session.expire_all()
    assert session.get(ReservationModel, RESERVATION_ID).status == "ACTIVE"
    vehicle = session.get(VehicleModel, vehicle_id)
    assert (vehicle.status, vehicle.odometer_km) == ("IN_USE", 59450)
    assert ("AVAILABLE", "IN_USE", "Pickup") in _status_changes(session)


def test_second_pickup_gives_409(api, vehicle_id):
    assert _pickup(api).status_code == 201
    response = _pickup(api, 59600)
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_RESERVATION_STATE"


def test_failed_pickup_rolls_back(api, session, vehicle_id):
    assert _pickup(api, items=ITEMS[:2]).status_code == 422
    session.expire_all()
    assert session.get(ReservationModel, RESERVATION_ID).status == "CONFIRMED"
    assert session.get(VehicleModel, vehicle_id).status == "AVAILABLE"
    assert session.scalars(select(HandoverRecordModel)).all() == []


def test_demo_return_raises_oil_alert_and_moves_vehicle_to_maintenance(api, session, vehicle_id):
    assert _pickup(api).status_code == 201

    response = _return(api, 60020)

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["tripKm"], body["kmLimitExceeded"], body["vehicleStatus"]) == (570, True, "IN_MAINTENANCE")
    [alert] = body["maintenanceAlerts"]
    assert (alert["ruleCode"], alert["level"], alert["status"], alert["plate"]) == (
        "OIL_CHANGE",
        "DUE",
        "OPEN",
        "06 FS 102",
    )
    session.expire_all()
    assert session.get(ReservationModel, RESERVATION_ID).status == "COMPLETED"
    vehicle = session.get(VehicleModel, vehicle_id)
    assert (vehicle.status, vehicle.odometer_km) == ("IN_MAINTENANCE", 60020)
    assert _status_changes(session)[-1] == ("IN_USE", "IN_MAINTENANCE", "Return: maintenance due")

    alerts = api.get("/api/v1/maintenance/alerts?status=OPEN", headers=DRIVER_MANAGER()).json()
    assert alerts["page"]["totalElements"] == 1


def DRIVER_MANAGER() -> dict[str, str]:  # noqa: N802 - reads like a constant at the call site
    return {"Authorization": f"Bearer {issue_token(uuid4(), Role.FLEET_MANAGER)}"}


def test_return_near_the_service_warns_but_keeps_vehicle_available(api, session, vehicle_id):
    """59,700 km is inside the 1,000 km warning window: DUE_SOON alert, vehicle stays usable."""
    assert _pickup(api).status_code == 201

    body = _return(api, 59700).json()

    assert (body["tripKm"], body["kmLimitExceeded"], body["vehicleStatus"]) == (250, False, "AVAILABLE")
    assert [a["level"] for a in body["maintenanceAlerts"]] == ["DUE_SOON"]
    session.expire_all()
    assert session.get(VehicleModel, vehicle_id).status == "AVAILABLE"


def test_severe_damage_return_puts_vehicle_out_of_service(api, session, vehicle_id):
    assert _pickup(api).status_code == 201

    damage = {"area": "FRONT", "severity": "SEVERE", "description": "Front bumper cracked"}
    body = _return(api, 59700, damages=[damage]).json()

    assert body["vehicleStatus"] == "OUT_OF_SERVICE"
    session.expire_all()
    assert session.get(VehicleModel, vehicle_id).status == "OUT_OF_SERVICE"
    [report] = session.scalars(select(DamageReportModel)).all()
    assert (report.vehicle_id, report.reservation_id, report.severity) == (
        vehicle_id,
        RESERVATION_ID,
        "SEVERE",
    )


def test_return_before_pickup_gives_409_and_lower_mileage_gives_422(api, session, vehicle_id):
    assert _return(api, 60020).status_code == 409
    assert _pickup(api).status_code == 201

    response = _return(api, 59000)

    assert response.status_code == 422
    assert response.json()["code"] == "ODOMETER_DECREASED"
    session.expire_all()
    assert session.get(ReservationModel, RESERVATION_ID).status == "ACTIVE"
    assert session.get(VehicleModel, vehicle_id).status == "IN_USE"
