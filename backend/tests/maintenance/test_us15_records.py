"""US-15 (#100): record completed maintenance and release the vehicle. TC-MNT-08 and TC-MNT-09."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.models import UserModel
from app.modules.maintenance import api as maintenance_api
from app.modules.maintenance.models import (
    MaintenanceAlertModel,
    MaintenancePlanModel,
    MaintenanceRecordModel,
    MaintenanceRecordRuleModel,
    MaintenanceRuleModel,
)
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.models import VehicleModel
from app.shared.security import Role, issue_token

URL = "/api/v1/maintenance/records"
NOW = datetime.now(UTC)
TODAY = NOW.astimezone(ZoneInfo("Europe/Istanbul")).date()


@pytest.fixture
def officer(session: Session) -> UserModel:
    user = UserModel(
        email="officer@fleetsync.example",
        full_name="Demo Maintenance Officer",
        role="MAINTENANCE_OFFICER",
        password_hash="not-used",
    )
    session.add(user)
    session.commit()
    return user


def _auth(user_id: UUID, role: Role = Role.MAINTENANCE_OFFICER) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, role)}"}


@pytest.fixture
def due_vehicle(session: Session, add_vehicle) -> UUID:
    """06 FS 102 back from the demo trip at 60,020 km: oil change DUE, vehicle IN_MAINTENANCE."""
    vehicle_id = add_vehicle(
        60020, plate="06 FS 102", OIL_CHANGE=(50000, TODAY - timedelta(days=100)), TIRE_LIFE=(50000, TODAY)
    )
    maintenance_api.evaluate_trip(session, vehicle_id, 60020, NOW)
    session.get(VehicleModel, vehicle_id).status = "IN_MAINTENANCE"
    session.commit()
    return vehicle_id


def _body(vehicle_id: UUID, **changes) -> dict:
    body = {
        "vehicleId": str(vehicle_id),
        "ruleCodes": ["OIL_CHANGE"],
        "odometerKm": 60025,
        "performedAt": TODAY.isoformat(),
        "cost": 4850.00,
        "workshop": "Campus maintenance workshop",
        "notes": "Oil and oil filter replaced.",
    }
    return body | changes


def _alerts(session: Session, vehicle_id: UUID) -> list[MaintenanceAlertModel]:
    session.expire_all()
    return list(
        session.scalars(select(MaintenanceAlertModel).where(MaintenanceAlertModel.vehicle_id == vehicle_id))
    )


def test_recording_the_oil_change_releases_the_vehicle(api: TestClient, session, officer, due_vehicle):
    """TC-MNT-08 (AC1)."""
    [alert] = _alerts(session, due_vehicle)

    res = api.post(URL, json=_body(due_vehicle), headers=_auth(officer.id))

    assert res.status_code == 201
    body = res.json()
    UUID(body.pop("id"))
    assert body == {
        "vehicleId": str(due_vehicle),
        "ruleCodes": ["OIL_CHANGE"],
        "odometerKm": 60025,
        "performedAt": TODAY.isoformat(),
        "cost": 4850.0,
        "workshop": "Campus maintenance workshop",
        "notes": "Oil and oil filter replaced.",
        "recordedBy": {"id": str(officer.id), "fullName": "Demo Maintenance Officer"},
        "resolvedAlertIds": [str(alert.id)],
        "vehicleStatus": "AVAILABLE",
    }
    [resolved] = _alerts(session, due_vehicle)
    assert resolved.status == "RESOLVED"
    assert resolved.resolved_at is not None
    assert str(resolved.resolved_by_record_id) == res.json()["id"]
    vehicle = vehicle_api.get_vehicle(session, due_vehicle)
    assert (vehicle.status, vehicle.odometer_km) == ("AVAILABLE", 60025)


def test_the_interval_restarts(api: TestClient, session, officer, due_vehicle):
    """TC-MNT-08 (AC1): the oil change is next due 10,000 km after the service."""
    api.post(URL, json=_body(due_vehicle), headers=_auth(officer.id))

    res = api.get(f"/api/v1/vehicles/{due_vehicle}/maintenance-status", headers=_auth(officer.id))

    oil = next(item for item in res.json()["evaluations"] if item["ruleCode"] == "OIL_CHANGE")
    assert (oil["lastServiceKm"], oil["nextDueKm"], oil["remainingKm"], oil["status"]) == (
        60025,
        70025,
        10000,
        "OK",
    )
    assert oil["lastServiceDate"] == TODAY.isoformat()


def test_record_and_its_rules_are_stored(api: TestClient, session, officer, due_vehicle):
    res = api.post(
        URL, json=_body(due_vehicle, ruleCodes=["OIL_CHANGE", "TIRE_LIFE"]), headers=_auth(officer.id)
    )

    record = session.get(MaintenanceRecordModel, UUID(res.json()["id"]))
    assert (record.vehicle_id, record.odometer_km, record.recorded_by) == (due_vehicle, 60025, officer.id)
    rule_codes = session.scalars(
        select(MaintenanceRuleModel.code)
        .join(MaintenanceRecordRuleModel, MaintenanceRecordRuleModel.rule_id == MaintenanceRuleModel.id)
        .where(MaintenanceRecordRuleModel.record_id == record.id)
        .order_by(MaintenanceRuleModel.code)
    ).all()
    assert rule_codes == ["OIL_CHANGE", "TIRE_LIFE"]
    plans = session.scalars(
        select(MaintenancePlanModel).where(MaintenancePlanModel.vehicle_id == due_vehicle)
    ).all()
    assert {(p.last_service_km, p.last_service_date) for p in plans} == {(60025, TODAY)}


def test_vehicle_stays_in_maintenance_while_another_rule_is_due(
    api: TestClient, session, officer, add_vehicle
):
    """AC2."""
    vehicle_id = add_vehicle(60020, OIL_CHANGE=(50000, TODAY), TIRE_LIFE=(20000, TODAY))
    maintenance_api.evaluate_trip(session, vehicle_id, 60020, NOW)
    session.get(VehicleModel, vehicle_id).status = "IN_MAINTENANCE"
    session.commit()

    res = api.post(URL, json=_body(vehicle_id), headers=_auth(officer.id))

    assert res.status_code == 201
    assert res.json()["vehicleStatus"] == "IN_MAINTENANCE"
    assert {(a.rule_id is not None, a.status) for a in _alerts(session, vehicle_id)} == {
        (True, "RESOLVED"),
        (True, "OPEN"),
    }
    assert vehicle_api.get_vehicle(session, vehicle_id).status == "IN_MAINTENANCE"


def test_lower_mileage_is_rejected_and_nothing_is_saved(api: TestClient, session, officer, due_vehicle):
    """TC-MNT-09 (AC3)."""
    res = api.post(URL, json=_body(due_vehicle, odometerKm=59000), headers=_auth(officer.id))

    assert res.status_code == 422
    assert res.json()["code"] == "ODOMETER_DECREASED"
    assert res.json()["detail"] == (
        "The maintenance mileage (59,000 km) cannot be lower than the vehicle's recorded mileage (60,020 km)."
    )
    session.expire_all()
    assert session.scalars(select(MaintenanceRecordModel)).all() == []
    assert [a.status for a in _alerts(session, due_vehicle)] == ["OPEN"]


def test_same_mileage_is_accepted(api: TestClient, officer, due_vehicle):
    res = api.post(URL, json=_body(due_vehicle, odometerKm=60020), headers=_auth(officer.id))

    assert res.status_code == 201


def test_mileage_10_000_km_above_the_recorded_value_is_accepted(api: TestClient, officer, due_vehicle):
    res = api.post(URL, json=_body(due_vehicle, odometerKm=70020), headers=_auth(officer.id))

    assert res.status_code == 201


@pytest.mark.parametrize("odometer_km", [70021, 9_999_999])
def test_implausible_mileage_is_rejected_and_nothing_changes(
    api: TestClient, session, officer, due_vehicle, odometer_km
):
    """A typing error must not raise the vehicle's mileage, because it can never be lowered again."""
    res = api.post(URL, json=_body(due_vehicle, odometerKm=odometer_km), headers=_auth(officer.id))

    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"
    assert [error["field"] for error in res.json()["errors"]] == ["odometerKm"]
    session.expire_all()
    assert vehicle_api.get_vehicle(session, due_vehicle).odometer_km == 60020
    assert session.scalars(select(MaintenanceRecordModel)).all() == []


def test_service_on_an_available_vehicle_keeps_it_available(api: TestClient, session, officer, add_vehicle):
    vehicle_id = add_vehicle(9500, OIL_CHANGE=(0, TODAY))
    maintenance_api.evaluate_trip(session, vehicle_id, 9500, NOW)
    session.commit()

    res = api.post(URL, json=_body(vehicle_id, odometerKm=9500), headers=_auth(officer.id))

    assert res.json()["vehicleStatus"] == "AVAILABLE"
    assert len(res.json()["resolvedAlertIds"]) == 1


def test_only_the_alerts_of_the_recorded_rules_are_resolved(api: TestClient, session, officer, due_vehicle):
    res = api.post(URL, json=_body(due_vehicle, ruleCodes=["TIRE_LIFE"]), headers=_auth(officer.id))

    assert res.json()["resolvedAlertIds"] == []
    assert res.json()["vehicleStatus"] == "IN_MAINTENANCE"


def test_optional_fields_can_be_left_out(api: TestClient, officer, due_vehicle):
    body = {k: v for k, v in _body(due_vehicle).items() if k not in ("cost", "workshop", "notes")}

    res = api.post(URL, json=body, headers=_auth(officer.id))

    assert res.status_code == 201
    assert (res.json()["cost"], res.json()["workshop"], res.json()["notes"]) == (None, None, None)


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"ruleCodes": []}, "ruleCodes"),
        ({"ruleCodes": ["BRAKES"]}, "ruleCodes"),
        ({"ruleCodes": ["OIL_CHANGE", "OIL_CHANGE"]}, "ruleCodes"),
        ({"odometerKm": -1}, "odometerKm"),
        ({"cost": -1}, "cost"),
        ({"workshop": "x" * 121}, "workshop"),
        ({"notes": "x" * 1001}, "notes"),
        ({"performedAt": (TODAY + timedelta(days=1)).isoformat()}, "performedAt"),
    ],
)
def test_invalid_records_are_400(api: TestClient, session, officer, due_vehicle, changes, field):
    res = api.post(URL, json=_body(due_vehicle, **changes), headers=_auth(officer.id))

    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"
    assert field in {error["field"] for error in res.json()["errors"]}
    session.expire_all()
    assert session.scalars(select(MaintenanceRecordModel)).all() == []


def test_unknown_vehicle_is_404(api: TestClient, officer):
    res = api.post(URL, json=_body(uuid4()), headers=_auth(officer.id))

    assert res.status_code == 404


@pytest.mark.parametrize("role", [Role.STAFF, Role.FLEET_MANAGER])
def test_only_a_maintenance_officer_can_record(api: TestClient, officer, due_vehicle, role):
    res = api.post(URL, json=_body(due_vehicle), headers=_auth(officer.id, role))

    assert res.status_code == 403


def test_without_token_returns_401(api: TestClient, due_vehicle):
    assert api.post(URL, json=_body(due_vehicle)).status_code == 401
