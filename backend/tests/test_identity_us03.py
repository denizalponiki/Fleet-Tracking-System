"""Tests for US-03: driving licence registration, renewal rule, and driver profile retrieval."""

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
def staff_driver(db_session: Session) -> UserModel:
    user = UserModel(
        id=uuid4(),
        email="driver1@campus.edu.tr",
        full_name="Can Driver",
        role=Role.STAFF.value,
        password_hash=hash_password("demo1234"),
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(DriverProfileModel(user_id=user.id, phone="+90 555 111 22 33", employee_no="P-1001"))
    db_session.commit()
    return user


def _headers(user_id, role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, role)}"}


def test_us03_ac1_add_license_defaults_to_unverified_and_lists_profile(
    identity_client: TestClient,
    staff_driver: UserModel,
):
    today = date.today()
    res = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "B",
            "licenseNumber": "TR-B-10001",
            "issuedAt": (today - timedelta(days=365)).isoformat(),
            "expiresAt": (today + timedelta(days=1825)).isoformat(),
        },
    )
    assert res.status_code == 201
    created = res.json()
    assert created["licenseClass"] == "B"
    assert created["licenseNumber"] == "TR-B-10001"
    assert created["verified"] is False

    list_res = identity_client.get(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    profile_res = identity_client.get(
        f"/api/v1/drivers/{staff_driver.id}",
        headers=_headers(staff_driver.id, Role.STAFF),
    )
    assert profile_res.status_code == 200
    profile = profile_res.json()
    assert profile["userId"] == str(staff_driver.id)
    assert profile["canDrive"] is False
    assert len(profile["licenses"]) == 1


def test_us03_ac2_duplicate_license_number_or_active_class_returns_409(
    identity_client: TestClient,
    staff_driver: UserModel,
):
    today = date.today()
    first = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "B",
            "licenseNumber": "TR-B-20001",
            "issuedAt": (today - timedelta(days=100)).isoformat(),
            "expiresAt": (today + timedelta(days=1000)).isoformat(),
        },
    )
    assert first.status_code == 201

    dup_num = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "BE",
            "licenseNumber": "TR-B-20001",
            "issuedAt": (today - timedelta(days=100)).isoformat(),
            "expiresAt": (today + timedelta(days=1000)).isoformat(),
        },
    )
    assert dup_num.status_code == 409
    assert dup_num.json()["code"] == "DUPLICATE_LICENSE"

    dup_class = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "B",
            "licenseNumber": "TR-B-20002",
            "issuedAt": (today - timedelta(days=100)).isoformat(),
            "expiresAt": (today + timedelta(days=1000)).isoformat(),
        },
    )
    assert dup_class.status_code == 409
    assert dup_class.json()["code"] == "DUPLICATE_LICENSE"


def test_us03_renewal_allowed_when_previous_class_license_expired(
    identity_client: TestClient,
    staff_driver: UserModel,
    db_session: Session,
):
    today = date.today()
    expired_lic = DrivingLicenseModel(
        id=uuid4(),
        driver_id=staff_driver.id,
        license_class="B",
        license_number="TR-B-OLD-01",
        issued_at=today - timedelta(days=2000),
        expires_at=today - timedelta(days=10),
        verified=True,
    )
    db_session.add(expired_lic)
    db_session.commit()

    renew_res = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "B",
            "licenseNumber": "TR-B-NEW-01",
            "issuedAt": today.isoformat(),
            "expiresAt": (today + timedelta(days=1825)).isoformat(),
        },
    )
    assert renew_res.status_code == 201
    assert renew_res.json()["verified"] is False

    all_lics = identity_client.get(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
    ).json()
    assert len(all_lics) == 2


def test_us03_ac3_past_expiry_date_returns_400_validation_error(
    identity_client: TestClient,
    staff_driver: UserModel,
):
    today = date.today()
    res = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "B",
            "licenseNumber": "TR-B-EXP-01",
            "issuedAt": (today - timedelta(days=30)).isoformat(),
            "expiresAt": (today - timedelta(days=1)).isoformat(),
        },
    )
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_us03_other_staff_cannot_view_driver_profile_returns_403(
    identity_client: TestClient,
    staff_driver: UserModel,
):
    other_staff = uuid4()
    res = identity_client.get(
        f"/api/v1/drivers/{staff_driver.id}",
        headers=_headers(other_staff, Role.STAFF),
    )
    assert res.status_code == 403
    assert res.json()["code"] == "FORBIDDEN"


@pytest.mark.parametrize(
    ("issued_at", "expires_at", "expected_field"),
    [
        ("0001-01-01", "2030-01-01", "issuedAt"),
        ("2024-01-01", "9999-12-31", "expiresAt"),
        ("0001-01-01", "0001-12-31", "issuedAt"),
        ("9999-01-01", "9999-12-31", "expiresAt"),
    ],
)
def test_us03_unrealistic_license_years_return_400(
    identity_client: TestClient,
    staff_driver: UserModel,
    issued_at: str,
    expires_at: str,
    expected_field: str,
):
    res = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "B",
            "licenseNumber": "TR-B-30001",
            "issuedAt": issued_at,
            "expiresAt": expires_at,
        },
    )
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"
    assert any(err["field"] == expected_field for err in res.json()["errors"])


@pytest.mark.parametrize(
    "bad_number",
    [
        "TR-🚗-1234",
        "🚗🚗🚗",
        "TR@12345",
        "TR/12345",
        "---",
        "   ",
    ],
)
def test_us03_invalid_license_number_returns_400(
    identity_client: TestClient,
    staff_driver: UserModel,
    bad_number: str,
):
    today = date.today()
    res = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "B",
            "licenseNumber": bad_number,
            "issuedAt": (today - timedelta(days=30)).isoformat(),
            "expiresAt": (today + timedelta(days=365)).isoformat(),
        },
    )
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_us03_turkish_letters_spaces_and_hyphens_in_license_number_allowed(
    identity_client: TestClient,
    staff_driver: UserModel,
):
    today = date.today()
    res = identity_client.post(
        f"/api/v1/drivers/{staff_driver.id}/licenses",
        headers=_headers(staff_driver.id, Role.STAFF),
        json={
            "licenseClass": "B",
            "licenseNumber": "TR-ÇĞİÖŞÜ 1234",
            "issuedAt": (today - timedelta(days=30)).isoformat(),
            "expiresAt": (today + timedelta(days=365)).isoformat(),
        },
    )
    assert res.status_code == 201
    assert res.json()["licenseNumber"] == "TR-ÇĞİÖŞÜ 1234"
