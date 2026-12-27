"""T-28.1 (#208), T-28.2 (#209): POST /damage-reports and GET /vehicles/{vehicleId}/damage-reports (US-28).

Runs through the real reservation, vehicle, identity and maintenance modules on SQLite; nothing is
faked except the database engine.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.handover.models import DamageReportModel
from app.modules.identity.models import UserModel
from app.modules.reservation.models import LocationModel, ReservationModel
from app.modules.vehicle.models import VehicleModel, VehicleStatusChangeModel
from app.shared.db import Base, get_session
from app.shared.security import Role, issue_token

URL = "/api/v1/damage-reports"
DRIVER_ID = UUID("5a8c3e10-0000-4000-8000-000000000001")
MANAGER_ID = UUID("5a8c3e10-0000-4000-8000-000000000002")
VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000102")
OTHER_VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000103")
KONYA_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")
RESERVATION_ID = UUID("3f6a0000-0000-4000-8000-0000000000a1")
ITEMS = [{"code": code, "ok": True} for code in ("TIRES", "LIGHTS", "DOCUMENTS", "CLEANLINESS")]


def _vehicle(vehicle_id: UUID, plate: str) -> VehicleModel:
    return VehicleModel(
        id=vehicle_id,
        plate=plate,
        vehicle_type="MINIBUS",
        seat_count=9,
        fuel_type="DIESEL",
        tank_capacity_liters=90,
        required_license_class="D1",
        odometer_km=59450,
        status="AVAILABLE",
    )


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    start_at = datetime.now(UTC) + timedelta(hours=1)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        session.add_all(
            [
                UserModel(
                    id=user_id, email=email, full_name=name, role=role.value, password_hash="not-used-here"
                )
                for user_id, email, name, role in (
                    (DRIVER_ID, "elif.demir@campus.edu.tr", "Elif Demir", Role.STAFF),
                    (MANAGER_ID, "can.aydin@campus.edu.tr", "Can Aydin", Role.FLEET_MANAGER),
                )
            ]
        )
        session.add_all([_vehicle(VEHICLE_ID, "06 FS 102"), _vehicle(OTHER_VEHICLE_ID, "06 FS 103")])
        session.add(LocationModel(id=KONYA_ID, name="Konya Campus", city="Konya", distance_km_from_base=200))
        session.add(
            ReservationModel(
                id=RESERVATION_ID,
                vehicle_id=VEHICLE_ID,
                requester_id=DRIVER_ID,
                destination_id=KONYA_ID,
                purpose="Field trip",
                start_at=start_at,
                end_at=start_at + timedelta(hours=10),
                estimated_km=400,
                seats_needed=7,
                allow_ride_sharing=True,
                status="CONFIRMED",
                created_at=start_at - timedelta(days=1),
            )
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


def _auth(user_id: UUID = DRIVER_ID, role: Role = Role.STAFF) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, role)}"}


def _body(**changes: object) -> dict[str, object]:
    body: dict[str, object] = {
        "vehicleId": str(VEHICLE_ID),
        "area": "FRONT",
        "severity": "MINOR",
        "description": "Scratch on the front bumper",
    }
    body.update(changes)
    return body


def _report(api: TestClient, **changes: object):
    return api.post(URL, json=_body(**changes), headers=_auth())


def _history(api: TestClient, vehicle_id: UUID = VEHICLE_ID) -> list[dict]:
    response = api.get(f"/api/v1/vehicles/{vehicle_id}/damage-reports", headers=_auth())
    assert response.status_code == 200, response.text
    return response.json()


def _problem(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == code
    return response.json()


def _status(session: Session, vehicle_id: UUID = VEHICLE_ID) -> str:
    session.expire_all()
    return session.get(VehicleModel, vehicle_id).status


def _set_status(session: Session, status: str) -> None:
    session.get(VehicleModel, VEHICLE_ID).status = status
    session.commit()


def _pickup(api: TestClient):
    body = {"odometerKm": 59450, "fuelLevelPercent": 90, "items": ITEMS}
    return api.post(f"/api/v1/reservations/{RESERVATION_ID}/pickup", json=body, headers=_auth())


def _return(api: TestClient, damages=()):
    body = {"odometerKm": 59500, "fuelLevelPercent": 60, "items": ITEMS, "damages": list(damages)}
    return api.post(f"/api/v1/reservations/{RESERVATION_ID}/return", json=body, headers=_auth())


# ------------------------------------------------------------------ report a damage (AC1)


def test_report_is_saved_with_reporter_and_time(api, session):
    response = _report(api, reservationId=str(RESERVATION_ID), photoUrl="https://example.org/1.jpg")

    assert response.status_code == 201, response.text
    body = response.json()
    UUID(body.pop("id"))
    assert datetime.fromisoformat(body.pop("reportedAt")).tzinfo is not None
    assert body == {
        "vehicleId": str(VEHICLE_ID),
        "reservationId": str(RESERVATION_ID),
        "area": "FRONT",
        "severity": "MINOR",
        "description": "Scratch on the front bumper",
        "photoUrl": "https://example.org/1.jpg",
        "reportedBy": {"id": str(DRIVER_ID), "fullName": "Elif Demir"},
    }
    [saved] = session.scalars(select(DamageReportModel)).all()
    assert (saved.vehicle_id, saved.handover_id, saved.reported_by) == (VEHICLE_ID, None, DRIVER_ID)


def test_optional_fields_are_left_out_when_not_given(api):
    body = _report(api).json()
    assert "reservationId" not in body
    assert "photoUrl" not in body


@pytest.mark.parametrize("severity", ["MINOR", "MODERATE"])
def test_smaller_damage_keeps_the_vehicle_available(api, session, severity):
    assert _report(api, severity=severity).status_code == 201
    assert _status(session) == "AVAILABLE"


def test_severe_damage_takes_an_available_vehicle_out_of_service(api, session):
    assert _report(api, severity="SEVERE").status_code == 201
    assert _status(session) == "OUT_OF_SERVICE"
    [change] = session.scalars(select(VehicleStatusChangeModel)).all()
    assert (change.from_status, change.to_status, change.reason, change.changed_by) == (
        "AVAILABLE",
        "OUT_OF_SERVICE",
        "Severe damage reported",
        DRIVER_ID,
    )


@pytest.mark.parametrize("status", ["IN_MAINTENANCE", "OUT_OF_SERVICE"])
def test_severe_damage_on_a_vehicle_off_the_road_is_only_stored(api, session, status):
    _set_status(session, status)
    assert _report(api, severity="SEVERE").status_code == 201
    assert _status(session) == status
    assert len(_history(api)) == 1


# ------------------------------------------------------------------ SM-1: severe damage during a trip


def test_severe_damage_during_the_trip_is_applied_at_the_return(api, session):
    assert _pickup(api).status_code == 201
    assert _report(api, severity="SEVERE", reservationId=str(RESERVATION_ID)).status_code == 201
    assert _status(session) == "IN_USE"  # the driver still has the vehicle

    response = _return(api)

    assert response.status_code == 201, response.text
    assert response.json()["vehicleStatus"] == "OUT_OF_SERVICE"
    assert _status(session) == "OUT_OF_SERVICE"


def test_smaller_damage_during_the_trip_does_not_stop_the_vehicle(api, session):
    assert _pickup(api).status_code == 201
    assert _report(api, severity="MODERATE").status_code == 201
    assert _return(api).json()["vehicleStatus"] == "AVAILABLE"


def test_severe_damage_from_before_the_pickup_does_not_count_again(api, session):
    """It was already handled: the vehicle was repaired and is AVAILABLE again."""
    session.add(
        DamageReportModel(
            vehicle_id=VEHICLE_ID,
            area="REAR",
            severity="SEVERE",
            description="Rear door does not close",
            reported_by=DRIVER_ID,
            reported_at=datetime.now(UTC) - timedelta(days=20),
        )
    )
    session.commit()
    assert _pickup(api).status_code == 201
    assert _return(api).json()["vehicleStatus"] == "AVAILABLE"


# ------------------------------------------------------------------ damage history (AC2)


def test_history_lists_own_and_return_reports_newest_first(api, session):
    assert _report(api, description="First: scratch").status_code == 201
    assert _pickup(api).status_code == 201
    damage = {"area": "INTERIOR", "severity": "MINOR", "description": "Second: seat stain"}
    assert _return(api, damages=[damage]).status_code == 201
    third = api.post(
        URL, json=_body(description="Third: mirror"), headers=_auth(MANAGER_ID, Role.FLEET_MANAGER)
    )
    assert third.status_code == 201

    history = _history(api)

    assert [r["description"] for r in history] == ["Third: mirror", "Second: seat stain", "First: scratch"]
    assert [r["reportedBy"]["fullName"] for r in history] == ["Can Aydin", "Elif Demir", "Elif Demir"]
    assert history[1]["reservationId"] == str(RESERVATION_ID)


def test_history_is_empty_without_reports_and_per_vehicle(api):
    assert _report(api).status_code == 201
    assert _history(api, OTHER_VEHICLE_ID) == []


# ------------------------------------------------------------------ errors


@pytest.mark.parametrize("field", ["vehicleId", "area", "severity", "description"])
def test_missing_required_field_gives_400(api, session, field):
    body = _body()
    del body[field]
    _problem(api.post(URL, json=body, headers=_auth()), 400, "VALIDATION_ERROR")
    assert session.scalars(select(DamageReportModel)).all() == []


@pytest.mark.parametrize(
    "changes",
    [
        {"severity": "CRITICAL"},
        {"area": "WHEEL"},
        {"description": "no"},
        {"description": "x" * 501},
        {"photoUrl": "javascript:alert(1)"},
        {"vehicleId": "not-a-uuid"},
    ],
)
def test_invalid_field_gives_400(api, changes):
    _problem(_report(api, **changes), 400, "VALIDATION_ERROR")


def test_reservation_of_another_vehicle_gives_400(api, session):
    response = _report(api, vehicleId=str(OTHER_VEHICLE_ID), reservationId=str(RESERVATION_ID))
    problem = _problem(response, 400, "VALIDATION_ERROR")
    assert problem["errors"] == [
        {"field": "reservationId", "message": "The reservation is for another vehicle."}
    ]
    assert session.scalars(select(DamageReportModel)).all() == []


def test_unknown_vehicle_or_reservation_gives_404(api):
    _problem(_report(api, vehicleId=str(uuid4())), 404, "NOT_FOUND")
    _problem(_report(api, reservationId=str(uuid4())), 404, "NOT_FOUND")
    _problem(api.get(f"/api/v1/vehicles/{uuid4()}/damage-reports", headers=_auth()), 404, "NOT_FOUND")


def test_no_token_gives_401(api):
    _problem(api.post(URL, json=_body()), 401, "UNAUTHORIZED")
    _problem(api.get(f"/api/v1/vehicles/{VEHICLE_ID}/damage-reports"), 401, "UNAUTHORIZED")
