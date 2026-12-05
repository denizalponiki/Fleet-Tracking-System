"""Tests for US-04: driving licence verification by FLEET_MANAGER."""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.identity.models import DriverProfileModel, DrivingLicenseModel, UserModel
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


@pytest.fixture
def driver_with_unverified_license(db_session: Session) -> tuple[UserModel, DrivingLicenseModel]:
    user = UserModel(
        id=uuid4(),
        email="driver.verify@campus.edu.tr",
        full_name="Deniz Driver",
        role=Role.STAFF.value,
        password_hash=hash_password("demo1234"),
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(DriverProfileModel(user_id=user.id))
    db_session.flush()

    today = date.today()
    lic = DrivingLicenseModel(
        id=uuid4(),
        driver_id=user.id,
        license_class="B",
        license_number="TR-VER-001",
        issued_at=today - timedelta(days=365),
        expires_at=today + timedelta(days=1825),
        verified=False,
    )
    db_session.add(lic)
    db_session.commit()
    return user, lic


def _headers(user_id, role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, role)}"}


def test_us04_ac1_fleet_manager_verifies_license_and_updates_can_drive(
    identity_client: TestClient,
    driver_with_unverified_license: tuple[UserModel, DrivingLicenseModel],
):
    driver, lic = driver_with_unverified_license
    manager_id = uuid4()

    verify_res = identity_client.post(
        f"/api/v1/drivers/{driver.id}/licenses/{lic.id}/verify",
        headers=_headers(manager_id, Role.FLEET_MANAGER),
    )
    assert verify_res.status_code == 200
    body = verify_res.json()
    assert body["id"] == str(lic.id)
    assert body["verified"] is True
    assert body["verifiedBy"] == str(manager_id)
    assert "verifiedAt" in body

    profile_res = identity_client.get(
        f"/api/v1/drivers/{driver.id}",
        headers=_headers(driver.id, Role.STAFF),
    )
    assert profile_res.status_code == 200
    assert profile_res.json()["canDrive"] is True


@pytest.mark.parametrize("role", [Role.STAFF, Role.MAINTENANCE_OFFICER])
def test_us04_ac2_non_manager_cannot_verify_license_returns_403(
    identity_client: TestClient,
    driver_with_unverified_license: tuple[UserModel, DrivingLicenseModel],
    role: Role,
):
    driver, lic = driver_with_unverified_license
    res = identity_client.post(
        f"/api/v1/drivers/{driver.id}/licenses/{lic.id}/verify",
        headers=_headers(driver.id, role),
    )
    assert res.status_code == 403
    assert res.json()["code"] == "FORBIDDEN"


def test_us04_missing_license_returns_404_not_found(
    identity_client: TestClient,
    driver_with_unverified_license: tuple[UserModel, DrivingLicenseModel],
):
    driver, _ = driver_with_unverified_license
    res = identity_client.post(
        f"/api/v1/drivers/{driver.id}/licenses/{uuid4()}/verify",
        headers=_headers(uuid4(), Role.FLEET_MANAGER),
    )
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"
