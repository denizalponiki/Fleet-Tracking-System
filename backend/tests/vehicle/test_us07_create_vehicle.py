"""US-07 (#92): add a vehicle to the fleet. Test cases TC-VEH-01 to TC-VEH-08."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.maintenance.models import MaintenancePlanModel, MaintenanceRuleModel
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle import repository
from app.modules.vehicle.models import VehicleModel
from app.shared.db import Base, get_session
from app.shared.security import Role, issue_token

URL = "/api/v1/vehicles"

# The example body of createVehicle in docs/openapi.yaml.
BODY = {
    "plate": "06 FS 104",
    "brandModel": "Minibus 16+1",
    "type": "MINIBUS",
    "seatCount": 17,
    "fuelType": "DIESEL",
    "tankCapacityLiters": 80,
    "requiredLicenseClass": "D1",
    "odometerKm": 21000,
    "modelYear": 2023,
}


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        session.add_all(
            [
                MaintenanceRuleModel(
                    code="OIL_CHANGE",
                    name="Oil",
                    interval_km=10000,
                    interval_months=12,
                    warn_km=1000,
                    warn_days=30,
                ),
                MaintenanceRuleModel(code="INSPECTION", name="Inspection", interval_months=24, warn_days=30),
                MaintenanceRuleModel(code="OLD_RULE", name="Switched off", interval_km=1, active=False),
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


def _auth(role: Role = Role.FLEET_MANAGER) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


def _vehicle_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(VehicleModel))


def test_manager_adds_a_vehicle(api: TestClient):
    """TC-VEH-01"""
    res = api.post(URL, json=BODY, headers=_auth())

    assert res.status_code == 201
    body = res.json()
    UUID(body.pop("id"))
    maintenance = body.pop("maintenance")
    assert body == BODY | {"status": "AVAILABLE"}
    assert maintenance["overallStatus"] == "OK"
    assert maintenance["nextRuleCode"] == "OIL_CHANGE"
    assert maintenance["remainingKm"] == 10000
    assert maintenance["remainingDays"] in (365, 366)


def test_optional_fields_can_be_left_out(api: TestClient):
    body = {k: v for k, v in BODY.items() if k not in ("brandModel", "modelYear")}
    res = api.post(URL, json=body, headers=_auth())
    assert res.status_code == 201
    assert "brandModel" not in res.json()
    assert "modelYear" not in res.json()


def test_duplicate_plate_is_rejected(api: TestClient, session: Session):
    """TC-VEH-02"""
    assert api.post(URL, json=BODY, headers=_auth()).status_code == 201
    res = api.post(URL, json=BODY, headers=_auth())

    assert res.status_code == 409
    assert res.json()["code"] == "DUPLICATE_PLATE"
    assert res.json()["detail"] == "A vehicle with plate 06 FS 104 is already in the fleet."
    assert _vehicle_count(session) == 1


def test_duplicate_plate_added_at_the_same_time_is_rejected(api: TestClient, session: Session, monkeypatch):
    """Both requests pass the plate check; the unique constraint stops the second one."""
    assert api.post(URL, json=BODY, headers=_auth()).status_code == 201
    monkeypatch.setattr(repository, "plate_exists", lambda _session, _plate: False)
    res = api.post(URL, json=BODY, headers=_auth())

    assert res.status_code == 409
    assert res.json()["code"] == "DUPLICATE_PLATE"
    assert _vehicle_count(session) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("odometerKm", -1),  # TC-VEH-03
        ("odometerKm", 2_147_483_648),  # larger than the database column
        ("seatCount", 0),  # TC-VEH-04
        ("seatCount", 61),
        ("tankCapacityLiters", 0),  # TC-VEH-06
        ("tankCapacityLiters", 0.001),  # stored as 0.00
        ("tankCapacityLiters", 300.5),
        ("plate", "6 FS 104"),
        ("plate", "06FS104"),
        ("plate", "06 fs 104"),
        ("plate", "82 FS 104"),
        ("plate", "06 FS 104\n"),
        ("type", "BUS"),
        ("fuelType", "LPG"),
        ("requiredLicenseClass", "A"),
        ("modelYear", 1989),
        ("brandModel", "x" * 81),
    ],
)
def test_invalid_value_is_rejected(api: TestClient, session: Session, field: str, value: object):
    res = api.post(URL, json=BODY | {field: value}, headers=_auth())

    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"
    assert [e["field"] for e in res.json()["errors"]] == [field]
    assert _vehicle_count(session) == 0


def test_lowest_odometer_and_seat_count_are_accepted(api: TestClient):
    """TC-VEH-05"""
    res = api.post(URL, json=BODY | {"odometerKm": 0, "seatCount": 1}, headers=_auth())
    assert res.status_code == 201


@pytest.mark.parametrize("role", [Role.STAFF, Role.MAINTENANCE_OFFICER])
def test_other_roles_cannot_add_a_vehicle(api: TestClient, session: Session, role: Role):
    """TC-VEH-07"""
    res = api.post(URL, json=BODY, headers=_auth(role))
    assert res.status_code == 403
    assert res.json()["code"] == "FORBIDDEN"
    assert _vehicle_count(session) == 0


def test_without_token_returns_401(api: TestClient):
    assert api.post(URL, json=BODY).status_code == 401


def test_a_maintenance_plan_starts_for_every_active_rule(api: TestClient, session: Session):
    """TC-VEH-08"""
    before = datetime.now(ZoneInfo("Europe/Istanbul")).date()
    vehicle_id = UUID(api.post(URL, json=BODY, headers=_auth()).json()["id"])
    after = datetime.now(ZoneInfo("Europe/Istanbul")).date()

    plans = session.execute(
        select(MaintenanceRuleModel.code, MaintenancePlanModel)
        .join(MaintenanceRuleModel, MaintenanceRuleModel.id == MaintenancePlanModel.rule_id)
        .where(MaintenancePlanModel.vehicle_id == vehicle_id)
    ).all()
    assert {code for code, _ in plans} == {"OIL_CHANGE", "INSPECTION"}
    assert all(plan.last_service_km == 21000 for _, plan in plans)
    assert all(before <= plan.last_service_date <= after for _, plan in plans)


# ------------------------------------------------------------ facade for the other modules


def test_other_modules_can_read_an_added_vehicle(api: TestClient, session: Session):
    vehicle_id = UUID(api.post(URL, json=BODY | {"tankCapacityLiters": 80.5}, headers=_auth()).json()["id"])

    assert vehicle_api.get_vehicle(session, vehicle_id) == vehicle_api.VehicleSummaryDTO(
        id=vehicle_id,
        plate="06 FS 104",
        type="MINIBUS",
        seat_count=17,
        odometer_km=21000,
        status="AVAILABLE",
        required_license_class="D1",
    )
    assert vehicle_api.get_required_license_class(session, vehicle_id) == "D1"
    assert vehicle_api.get_tank_capacity_liters(session, vehicle_id) == Decimal("80.50")


def test_facade_returns_none_for_an_unknown_vehicle(session: Session):
    assert vehicle_api.get_vehicle(session, uuid4()) is None
    assert vehicle_api.get_required_license_class(session, uuid4()) is None
    assert vehicle_api.get_tank_capacity_liters(session, uuid4()) is None


def test_driver_eligibility_works_for_an_added_vehicle(api: TestClient):
    """US-05 returned 404 for every vehicle until this module had a fleet table."""
    vehicle_id = api.post(URL, json=BODY, headers=_auth()).json()["id"]
    user = api.post(
        "/api/v1/users",
        json={
            "email": "elif@campus.example",
            "fullName": "Elif Demir",
            "role": "STAFF",
            "password": "demo-1234",
        },
        headers=_auth(),
    ).json()

    res = api.get(
        f"/api/v1/drivers/{user['id']}/eligibility",
        params={"vehicleId": vehicle_id, "endAt": "2030-01-01T10:00:00+03:00"},
        headers=_auth(),
    )
    assert res.status_code == 200
    assert res.json()["eligible"] is False
