"""Tests for US-05: driver eligibility evaluation endpoint and cross-module identity API."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.identity import api as identity_api
from app.modules.identity.models import DriverProfileModel, DrivingLicenseModel, UserModel
from app.modules.vehicle import api as vehicle_api
from app.shared.db import Base, get_session
from app.shared.security import Role, hash_password, issue_token


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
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
def identity_client(db_session: Session):
    app = create_app()

    def _override_session():
        try:
            yield db_session
            db_session.commit()
        except Exception:
            db_session.rollback()
            raise

    app.dependency_overrides[get_session] = _override_session
    return TestClient(app)


def _create_driver(db_session: Session, email: str) -> UserModel:
    user = UserModel(
        id=uuid4(),
        email=email,
        full_name="Test Driver",
        role=Role.STAFF.value,
        password_hash=hash_password("demo1234"),
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(DriverProfileModel(user_id=user.id))
    db_session.commit()
    return user


def _headers(user_id: UUID, role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, role)}"}


def test_us05_ac1_verified_valid_license_is_eligible(
    identity_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    driver = _create_driver(db_session, "eligible@campus.edu.tr")
    vehicle_id = uuid4()
    today = date.today()
    db_session.add(
        DrivingLicenseModel(
            id=uuid4(),
            driver_id=driver.id,
            license_class="D1",
            license_number="TR-ELIG-01",
            issued_at=today - timedelta(days=365),
            expires_at=today + timedelta(days=365),
            verified=True,
            verified_by=uuid4(),
            verified_at=datetime.now(UTC),
        )
    )
    db_session.commit()

    monkeypatch.setattr(vehicle_api, "get_required_license_class", lambda _s, vid: "B" if vid == vehicle_id else None, raising=False)

    end_at = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    res = identity_client.get(
        f"/api/v1/drivers/{driver.id}/eligibility",
        params={"vehicleId": str(vehicle_id), "endAt": end_at},
        headers=_headers(driver.id, Role.STAFF),
    )
    assert res.status_code == 200
    body = res.json()
    assert body == {
        "driverId": str(driver.id),
        "vehicleId": str(vehicle_id),
        "eligible": True,
        "reasons": [],
    }


def test_us05_ac2_license_expiring_before_trip_end_returns_license_expired(
    identity_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    driver = _create_driver(db_session, "expiring@campus.edu.tr")
    vehicle_id = uuid4()
    today = date.today()
    db_session.add(
        DrivingLicenseModel(
            id=uuid4(),
            driver_id=driver.id,
            license_class="B",
            license_number="TR-EXP-02",
            issued_at=today - timedelta(days=365),
            expires_at=today + timedelta(days=2),
            verified=True,
            verified_by=uuid4(),
            verified_at=datetime.now(UTC),
        )
    )
    db_session.commit()

    monkeypatch.setattr(vehicle_api, "get_required_license_class", lambda _s, vid: "B" if vid == vehicle_id else None, raising=False)

    end_at = (datetime.now(UTC) + timedelta(days=10)).isoformat()
    res = identity_client.get(
        f"/api/v1/drivers/{driver.id}/eligibility",
        params={"vehicleId": str(vehicle_id), "endAt": end_at},
        headers=_headers(driver.id, Role.STAFF),
    )
    assert res.status_code == 200
    body = res.json()
    assert body["eligible"] is False
    assert body["reasons"][0]["code"] == "LICENSE_EXPIRED"


def test_us05_ac3_license_class_mismatch_returns_not_eligible(
    identity_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    driver = _create_driver(db_session, "mismatch@campus.edu.tr")
    vehicle_id = uuid4()
    today = date.today()
    db_session.add(
        DrivingLicenseModel(
            id=uuid4(),
            driver_id=driver.id,
            license_class="B",
            license_number="TR-MIS-03",
            issued_at=today - timedelta(days=365),
            expires_at=today + timedelta(days=500),
            verified=True,
            verified_by=uuid4(),
            verified_at=datetime.now(UTC),
        )
    )
    db_session.commit()

    monkeypatch.setattr(vehicle_api, "get_required_license_class", lambda _s, vid: "D1" if vid == vehicle_id else None, raising=False)

    end_at = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    res = identity_client.get(
        f"/api/v1/drivers/{driver.id}/eligibility",
        params={"vehicleId": str(vehicle_id), "endAt": end_at},
        headers=_headers(uuid4(), Role.FLEET_MANAGER),
    )
    assert res.status_code == 200
    body = res.json()
    assert body["eligible"] is False
    assert body["reasons"][0]["code"] == "LICENSE_CLASS_MISMATCH"


def test_us05_ac4_unverified_license_is_not_eligible_via_public_api(db_session: Session):
    driver = _create_driver(db_session, "unverified@campus.edu.tr")
    vehicle_id = uuid4()
    today = date.today()
    db_session.add(
        DrivingLicenseModel(
            id=uuid4(),
            driver_id=driver.id,
            license_class="B",
            license_number="TR-UNV-04",
            issued_at=today - timedelta(days=30),
            expires_at=today + timedelta(days=500),
            verified=False,
        )
    )
    db_session.commit()

    result = identity_api.check_driver_eligibility(
        session=db_session,
        driver_id=driver.id,
        vehicle_id=vehicle_id,
        required_license_class="B",
        end_at=datetime.now(UTC) + timedelta(days=2),
    )
    assert result.eligible is False
    assert result.reasons[0].code == "LICENSE_CLASS_MISMATCH"


def test_us05_other_staff_cannot_check_eligibility_returns_403(
    identity_client: TestClient,
    db_session: Session,
):
    driver = _create_driver(db_session, "private@campus.edu.tr")
    res = identity_client.get(
        f"/api/v1/drivers/{driver.id}/eligibility",
        params={"vehicleId": str(uuid4()), "endAt": (datetime.now(UTC) + timedelta(days=1)).isoformat()},
        headers=_headers(uuid4(), Role.STAFF),
    )
    assert res.status_code == 403
    assert res.json()["code"] == "FORBIDDEN"



def test_us05_end_at_timezone_offset_is_evaluated_in_istanbul(
    identity_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    driver = _create_driver(db_session, "tz.driver@campus.edu.tr")
    vehicle_id = uuid4()
    db_session.add(
        DrivingLicenseModel(
            id=uuid4(),
            driver_id=driver.id,
            license_class="B",
            license_number="TR-TZ-05",
            issued_at=date(2025, 1, 1),
            expires_at=date(2026, 6, 10),
            verified=True,
            verified_by=uuid4(),
            verified_at=datetime.now(UTC),
        )
    )
    db_session.commit()

    monkeypatch.setattr(
        vehicle_api,
        "get_required_license_class",
        lambda _s, vid: "B" if vid == vehicle_id else None,
        raising=False,
    )

    # 2026-06-10T20:59:59Z == 2026-06-10T23:59:59+03:00 -> Istanbul'da 10 Haziran, gecerli olmali
    res_ok = identity_client.get(
        f"/api/v1/drivers/{driver.id}/eligibility",
        params={"vehicleId": str(vehicle_id), "endAt": "2026-06-10T20:59:59Z"},
        headers=_headers(driver.id, Role.STAFF),
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["eligible"] is True

    # 2026-06-10T21:00:00Z == 2026-06-11T00:00:00+03:00 -> Istanbul'da 11 Haziran, suresi dolmus olmali
    res_exp = identity_client.get(
        f"/api/v1/drivers/{driver.id}/eligibility",
        params={"vehicleId": str(vehicle_id), "endAt": "2026-06-10T21:00:00Z"},
        headers=_headers(driver.id, Role.STAFF),
    )
    assert res_exp.status_code == 200
    assert res_exp.json()["eligible"] is False
    assert res_exp.json()["reasons"][0]["code"] == "LICENSE_EXPIRED"
