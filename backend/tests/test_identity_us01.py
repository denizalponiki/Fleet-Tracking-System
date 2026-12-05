"""Tests for US-01: login with email/password, JWT issuance, and GET /me."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.identity.api import UserDTO, get_user_summary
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


@pytest.fixture
def registered_user(db_session: Session) -> UserModel:
    user = UserModel(
        id=uuid4(),
        email="elif.demir@campus.edu.tr",
        full_name="Elif Demir",
        role=Role.STAFF.value,
        department="Computer Engineering",
        password_hash=hash_password("demo1234"),
    )
    db_session.add(user)
    db_session.commit()
    return user


def test_us01_ac1_login_success_returns_jwt_and_role(identity_client: TestClient, registered_user: UserModel):
    response = identity_client.post(
        "/api/v1/auth/login",
        json={"email": "Elif.Demir@campus.edu.tr", "password": "demo1234"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["tokenType"] == "Bearer"
    assert body["expiresIn"] == 3600
    assert isinstance(body["accessToken"], str) and len(body["accessToken"]) > 20
    assert body["user"] == {
        "id": str(registered_user.id),
        "email": "elif.demir@campus.edu.tr",
        "fullName": "Elif Demir",
        "role": "STAFF",
        "department": "Computer Engineering",
    }


def test_us01_ac2_login_wrong_password_returns_401_invalid_credentials(
    identity_client: TestClient,
    registered_user: UserModel,
):
    response = identity_client.post(
        "/api/v1/auth/login",
        json={"email": registered_user.email, "password": "wrongpassword"},
    )
    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "INVALID_CREDENTIALS"


def test_us01_ac2_login_unknown_email_returns_401_invalid_credentials(identity_client: TestClient):
    response = identity_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@campus.edu.tr", "password": "demo1234"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


def test_us01_login_invalid_payload_returns_400_validation_error(identity_client: TestClient):
    response = identity_client.post(
        "/api/v1/auth/login",
        json={"email": "not-an-email", "password": "123"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_us01_ac3_me_without_token_returns_401_unauthorized(identity_client: TestClient):
    response = identity_client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_us01_me_with_valid_token_returns_current_user(
    identity_client: TestClient,
    registered_user: UserModel,
):
    login_res = identity_client.post(
        "/api/v1/auth/login",
        json={"email": registered_user.email, "password": "demo1234"},
    )
    token = login_res.json()["accessToken"]

    me_res = identity_client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json() == {
        "id": str(registered_user.id),
        "email": "elif.demir@campus.edu.tr",
        "fullName": "Elif Demir",
        "role": "STAFF",
        "department": "Computer Engineering",
    }


def test_us01_me_for_missing_user_returns_401_unauthorized(identity_client: TestClient):
    ghost_token = issue_token(uuid4(), Role.STAFF)
    response = identity_client.get("/api/v1/me", headers={"Authorization": f"Bearer {ghost_token}"})
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_us01_public_facade_returns_plain_dto(db_session: Session, registered_user: UserModel):
    summary = get_user_summary(db_session, registered_user.id)
    assert isinstance(summary, UserDTO)
    assert summary.id == registered_user.id
    assert summary.role == Role.STAFF
    assert get_user_summary(db_session, uuid4()) is None
