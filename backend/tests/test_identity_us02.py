"""Tests for US-02: user account creation, role management, and pagination (GET/POST /users)."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.identity.models import UserModel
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


def _auth_header(role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


def test_us02_ac1_manager_creates_user_and_user_can_login(identity_client: TestClient):
    create_res = identity_client.post(
        "/api/v1/users",
        headers=_auth_header(Role.FLEET_MANAGER),
        json={
            "email": "Mert.Kaya@campus.edu.tr",
            "fullName": "Mert Kaya",
            "role": "STAFF",
            "department": "Mechanical Engineering",
            "password": "securepassword1",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["email"] == "mert.kaya@campus.edu.tr"
    assert created["fullName"] == "Mert Kaya"
    assert created["role"] == "STAFF"
    assert created["department"] == "Mechanical Engineering"

    login_res = identity_client.post(
        "/api/v1/auth/login",
        json={"email": "mert.kaya@campus.edu.tr", "password": "securepassword1"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["id"] == created["id"]


def test_us02_ac2_duplicate_email_returns_409(identity_client: TestClient):
    payload = {
        "email": "elif.demir@campus.edu.tr",
        "fullName": "Elif Demir",
        "role": "STAFF",
        "password": "demo1234",
    }
    first = identity_client.post("/api/v1/users", headers=_auth_header(Role.FLEET_MANAGER), json=payload)
    assert first.status_code == 201

    duplicate = identity_client.post(
        "/api/v1/users",
        headers=_auth_header(Role.FLEET_MANAGER),
        json={**payload, "email": "ELIF.DEMIR@campus.edu.tr"},
    )
    assert duplicate.status_code == 409
    assert duplicate.headers["content-type"] == "application/problem+json"
    assert duplicate.json()["code"] == "DUPLICATE_EMAIL"


@pytest.mark.parametrize("role", [Role.STAFF, Role.MAINTENANCE_OFFICER])
def test_us02_ac3_non_manager_cannot_create_or_list_users(identity_client: TestClient, role: Role):
    create_res = identity_client.post(
        "/api/v1/users",
        headers=_auth_header(role),
        json={
            "email": "blocked@campus.edu.tr",
            "fullName": "Blocked User",
            "role": "STAFF",
            "password": "demo1234",
        },
    )
    assert create_res.status_code == 403
    assert create_res.json()["code"] == "FORBIDDEN"

    list_res = identity_client.get("/api/v1/users", headers=_auth_header(role))
    assert list_res.status_code == 403
    assert list_res.json()["code"] == "FORBIDDEN"


def test_us02_list_users_supports_role_filter_and_pagination(identity_client: TestClient, db_session: Session):
    for idx, (email, role) in enumerate(
        [
            ("a@campus.edu.tr", Role.STAFF),
            ("b@campus.edu.tr", Role.STAFF),
            ("c@campus.edu.tr", Role.MAINTENANCE_OFFICER),
        ]
    ):
        db_session.add(
            UserModel(
                id=uuid4(),
                email=email,
                full_name=f"User {idx}",
                role=role.value,
                password_hash=hash_password("demo1234"),
            )
        )
    db_session.commit()

    page0 = identity_client.get(
        "/api/v1/users?role=STAFF&page=0&size=1",
        headers=_auth_header(Role.FLEET_MANAGER),
    )
    assert page0.status_code == 200
    body = page0.json()
    assert len(body["content"]) == 1
    assert body["content"][0]["role"] == "STAFF"
    assert body["page"] == {"page": 0, "size": 1, "totalElements": 2, "totalPages": 2}


def test_us02_invalid_user_payload_returns_400(identity_client: TestClient):
    res = identity_client.post(
        "/api/v1/users",
        headers=_auth_header(Role.FLEET_MANAGER),
        json={"email": "bad-email", "fullName": "A", "role": "STAFF", "password": "short"},
    )
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_us02_whitespace_only_full_name_returns_400(identity_client: TestClient):
    res = identity_client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {issue_token(uuid4(), Role.FLEET_MANAGER)}"},
        json={
            "email": "blank.name@campus.edu.tr",
            "fullName": "   ",
            "role": "STAFF",
            "password": "password123",
        },
    )
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_reset_password_manager_updates_password_and_old_password_fails(identity_client: TestClient):
    create_res = identity_client.post(
        "/api/v1/users",
        headers=_auth_header(Role.FLEET_MANAGER),
        json={
            "email": "reset.user@campus.edu.tr",
            "fullName": "Reset User",
            "role": "STAFF",
            "password": "oldpassword1",
        },
    )
    assert create_res.status_code == 201
    user_id = create_res.json()["id"]

    reset_res = identity_client.put(
        f"/api/v1/users/{user_id}/password",
        headers=_auth_header(Role.FLEET_MANAGER),
        json={"password": "newpassword123"},
    )
    assert reset_res.status_code == 204
    assert reset_res.content == b""

    old_login = identity_client.post(
        "/api/v1/auth/login",
        json={"email": "reset.user@campus.edu.tr", "password": "oldpassword1"},
    )
    assert old_login.status_code == 401

    new_login = identity_client.post(
        "/api/v1/auth/login",
        json={"email": "reset.user@campus.edu.tr", "password": "newpassword123"},
    )
    assert new_login.status_code == 200
    assert new_login.json()["user"]["id"] == user_id


def test_reset_password_unknown_user_returns_404(identity_client: TestClient):
    res = identity_client.put(
        f"/api/v1/users/{uuid4()}/password",
        headers=_auth_header(Role.FLEET_MANAGER),
        json={"password": "newpassword123"},
    )
    assert res.status_code == 404
    assert res.headers["content-type"] == "application/problem+json"
    assert res.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize("role", [Role.STAFF, Role.MAINTENANCE_OFFICER])
def test_reset_password_non_manager_returns_403(identity_client: TestClient, role: Role):
    res = identity_client.put(
        f"/api/v1/users/{uuid4()}/password",
        headers=_auth_header(role),
        json={"password": "newpassword123"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "FORBIDDEN"


@pytest.mark.parametrize("bad_password", ["short", "        "])
def test_reset_password_short_or_blank_returns_400(identity_client: TestClient, bad_password: str):
    res = identity_client.put(
        f"/api/v1/users/{uuid4()}/password",
        headers=_auth_header(Role.FLEET_MANAGER),
        json={"password": bad_password},
    )
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_reset_password_unauthenticated_returns_401(identity_client: TestClient):
    res = identity_client.put(
        f"/api/v1/users/{uuid4()}/password",
        json={"password": "newpassword123"},
    )
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"
