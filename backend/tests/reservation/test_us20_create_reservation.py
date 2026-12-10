"""US-20 · Reserve a vehicle for a trip. One test covers each acceptance criterion."""

from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.modules.identity import api as identity_api
from app.modules.identity.domain import DriverEligibilityDTO, EligibilityReasonDTO
from app.modules.identity.models import UserModel
from app.modules.maintenance import api as maintenance_api
from app.modules.maintenance.api import MaintenanceFinding, TripMaintenance
from app.modules.reservation import models as reservation_models  # noqa: F401  (register tables)
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.db import Base, get_session
from app.shared.security import Role, hash_password, issue_token

IST = ZoneInfo("Europe/Istanbul")
VEHICLE_ID = uuid4()
KONYA = "9c2b0000-0000-4000-8000-00000000c042"


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def staff(db_session: Session) -> UserModel:
    user = UserModel(
        id=uuid4(),
        email="elif.demir@campus.edu.tr",
        full_name="Elif Demir",
        role=Role.STAFF.value,
        password_hash=hash_password("demo1234"),
    )
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture
def reservation_client(app, db_session: Session, staff: UserModel, monkeypatch: pytest.MonkeyPatch):
    vehicle = VehicleSummaryDTO(
        id=VEHICLE_ID,
        plate="06 FS 102",
        type="MINIBUS",
        seat_count=9,
        odometer_km=59450,
        status="AVAILABLE",
        required_license_class="B",
    )
    monkeypatch.setattr(
        vehicle_api, "get_vehicle", lambda session, vehicle_id: vehicle if vehicle_id == VEHICLE_ID else None
    )
    monkeypatch.setattr(
        identity_api,
        "check_driver_eligibility",
        lambda *args, **kwargs: DriverEligibilityDTO(
            driver_id=staff.id, vehicle_id=VEHICLE_ID, eligible=True, reasons=[]
        ),
    )
    monkeypatch.setattr(
        maintenance_api,
        "assess_for_trip",
        lambda session, vehicle_id, estimated_km, end_at: TripMaintenance(),
    )

    def _override_session():
        try:
            yield db_session
            db_session.commit()
        except Exception:
            db_session.rollback()
            raise

    app.dependency_overrides[get_session] = _override_session
    return TestClient(app)


def _headers(user_id) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, Role.STAFF)}"}


def _body(start: datetime, end: datetime) -> dict:
    return {
        "vehicleId": str(VEHICLE_ID),
        "destinationId": KONYA,
        "purpose": "Laboratory visit at the Konya campus",
        "startAt": start.isoformat(),
        "endAt": end.isoformat(),
        "estimatedKm": 400,
        "seatsNeeded": 7,
        "allowRideSharing": True,
    }


def _at(hour: int, day: int = 12) -> datetime:
    return datetime(2026, 11, day, hour, 0, tzinfo=IST)


def test_ac1_free_safe_vehicle_is_confirmed(reservation_client: TestClient, staff: UserModel):
    response = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(10), _at(12)), headers=_headers(staff.id)
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "CONFIRMED"
    assert body["vehicle"]["plate"] == "06 FS 102"
    assert body["destination"]["name"] == "Konya Campus"
    assert body["destination"]["distanceKmFromBase"] == 200
    assert body["seatsAvailable"] == 2
    assert response.headers["location"].endswith(f"/reservations/{body['id']}")


def test_ac2_overlapping_reservation_is_rejected(reservation_client: TestClient, staff: UserModel):
    first = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(10), _at(12)), headers=_headers(staff.id)
    )
    assert first.status_code == 201
    second = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(11), _at(13)), headers=_headers(staff.id)
    )
    assert second.status_code == 409
    assert second.json()["code"] == "RESERVATION_CONFLICT"


def test_ac3_back_to_back_reservation_is_accepted(reservation_client: TestClient, staff: UserModel):
    first = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(10), _at(12)), headers=_headers(staff.id)
    )
    assert first.status_code == 201
    second = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(12), _at(14)), headers=_headers(staff.id)
    )
    assert second.status_code == 201
    assert second.json()["status"] == "CONFIRMED"
    assert second.json()["id"] != first.json()["id"]


def test_ac4_maintenance_block_is_rejected(
    reservation_client: TestClient, staff: UserModel, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(
        maintenance_api,
        "assess_for_trip",
        lambda session, vehicle_id, estimated_km, end_at: TripMaintenance(
            blocks=(MaintenanceFinding("MAINTENANCE_DUE", "Oil change is due before the trip ends."),)
        ),
    )
    response = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(10), _at(12)), headers=_headers(staff.id)
    )
    assert response.status_code == 409
    assert response.json()["code"] == "VEHICLE_MAINTENANCE_DUE"


def test_ac5_end_before_start_is_rejected(reservation_client: TestClient, staff: UserModel):
    response = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(12), _at(10)), headers=_headers(staff.id)
    )
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ac5_more_than_14_days_is_rejected(reservation_client: TestClient, staff: UserModel):
    start = _at(8)
    end = start + timedelta(days=14, minutes=1)
    response = reservation_client.post(
        "/api/v1/reservations", json=_body(start, end), headers=_headers(staff.id)
    )
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("LICENSE_CLASS_MISMATCH", "The vehicle requires a verified class D1 licence."),
        ("LICENSE_EXPIRED", "The class B licence expires before the trip ends."),
    ],
)
def test_ineligible_licence_returns_422(
    reservation_client: TestClient,
    staff: UserModel,
    monkeypatch: pytest.MonkeyPatch,
    code: str,
    message: str,
):
    monkeypatch.setattr(
        identity_api,
        "check_driver_eligibility",
        lambda *args, **kwargs: DriverEligibilityDTO(
            driver_id=staff.id,
            vehicle_id=VEHICLE_ID,
            eligible=False,
            reasons=[EligibilityReasonDTO(code=code, message=message)],
        ),
    )
    response = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(10), _at(12)), headers=_headers(staff.id)
    )
    assert response.status_code == 422
    assert response.json()["code"] == code


def test_concurrent_overlap_exclusion_constraint_maps_to_409(
    reservation_client: TestClient, staff: UserModel, monkeypatch: pytest.MonkeyPatch
):
    class _PgExclusionError(Exception):
        sqlstate = "23P01"

    def _raise_exclusion(session, reservation):
        del session, reservation
        raise IntegrityError("INSERT INTO reservation ...", {}, _PgExclusionError())

    monkeypatch.setattr("app.modules.reservation.service.add_reservation", _raise_exclusion)
    response = reservation_client.post(
        "/api/v1/reservations", json=_body(_at(10), _at(12)), headers=_headers(staff.id)
    )
    assert response.status_code == 409
    assert response.json()["code"] == "RESERVATION_CONFLICT"
