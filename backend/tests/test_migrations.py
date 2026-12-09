"""The Alembic migrations build the schema in docs/uml/er_diagram.md §4.

Tests marked with `postgres` need a disposable PostgreSQL database and are skipped without one:

    TEST_DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/fleet_test uv run pytest

They drop every table in that database, so its name must end with `_test`.
"""

import io
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, make_url, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.main import create_app
from app.shared.config import get_settings
from app.shared.db import Base, get_session
from app.shared.security import Role, hash_password, issue_token

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

postgres = pytest.mark.skipif(TEST_DATABASE_URL is None, reason="TEST_DATABASE_URL is not set")


def _config(**kwargs) -> Config:
    return Config(str(ALEMBIC_INI), **kwargs)


def test_migrations_have_a_single_head():
    """Two migrations with the same parent break `alembic upgrade head`; rebase the newer one."""
    assert len(ScriptDirectory.from_config(_config()).get_heads()) == 1


def test_every_orm_table_is_created_by_a_migration():
    sql = io.StringIO()
    command.upgrade(_config(output_buffer=sql), "head", sql=True)
    missing = [name for name in Base.metadata.tables if f"CREATE TABLE {name} (" not in sql.getvalue()]
    assert missing == []


@pytest.fixture
def engine(monkeypatch):
    """A migrated, otherwise empty database."""
    if not (make_url(TEST_DATABASE_URL).database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must name a disposable database ending with _test")
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    get_settings.cache_clear()
    command.downgrade(_config(), "base")
    command.upgrade(_config(), "head")
    engine = create_engine(TEST_DATABASE_URL)
    yield engine
    engine.dispose()
    command.downgrade(_config(), "base")
    get_settings.cache_clear()


def _add_user(conn, email: str, role: Role = Role.STAFF):
    return conn.scalar(
        text("INSERT INTO app_user (email, password_hash, full_name, role) VALUES (:e, :p, 'Elif Demir', :r) RETURNING id"),
        {"e": email, "p": hash_password("demo1234"), "r": role.value},
    )


@postgres
def test_downgrade_removes_every_table(engine):
    command.downgrade(_config(), "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}


@postgres
def test_every_orm_column_exists(engine):
    inspector = inspect(engine)
    missing = [
        f"{table.name}.{column.name}"
        for table in Base.metadata.tables.values()
        for column in table.columns
        if column.name not in {c["name"] for c in inspector.get_columns(table.name)}
    ]
    assert missing == []


@postgres
def test_default_maintenance_rules_are_seeded(engine):
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT code, interval_km, interval_months, warn_km, warn_days, active FROM maintenance_rule ORDER BY code"
        )).all()
    assert [tuple(r) for r in rows] == [
        ("INSPECTION", None, 24, None, 30, True),
        ("OIL_CHANGE", 10000, 12, 1000, 30, True),
        ("TIRE_LIFE", 40000, 48, 2000, 60, True),
    ]


@postgres
def test_email_is_unique_regardless_of_case(engine):
    with engine.begin() as conn:
        _add_user(conn, "elif.demir@campus.edu.tr")
    with pytest.raises(IntegrityError, match="ux_app_user_email"), engine.begin() as conn:
        _add_user(conn, "Elif.Demir@campus.edu.tr")


@postgres
def test_overlapping_reservations_are_rejected_but_back_to_back_is_allowed(engine):
    start = datetime(2027, 1, 10, 8, tzinfo=UTC)
    with engine.begin() as conn:
        ids = {
            "u": _add_user(conn, "elif.demir@campus.edu.tr"),
            "v": conn.scalar(text(
                "INSERT INTO vehicle (plate, vehicle_type, seat_count, fuel_type, tank_capacity_liters,"
                " required_license_class, odometer_km)"
                " VALUES ('06 FS 102', 'MINIBUS', 9, 'DIESEL', 90, 'B', 59450) RETURNING id")),
            "d": conn.scalar(text(
                "INSERT INTO location (name, city, distance_km_from_base) VALUES ('Konya Campus', 'Konya', 200) RETURNING id")),
        }

    def reserve(from_hour: int, to_hour: int) -> None:
        with engine.begin() as conn:
            conn.execute(
                text("INSERT INTO reservation (vehicle_id, requester_id, destination_id, purpose, start_at, end_at,"
                     " estimated_km, seats_needed) VALUES (:v, :u, :d, 'Field trip', :s, :e, 400, 7)"),
                {**ids, "s": start + timedelta(hours=from_hour), "e": start + timedelta(hours=to_hour)},
            )

    reserve(0, 4)
    reserve(4, 8)
    with pytest.raises(IntegrityError, match="ex_reservation_no_overlap") as error:
        reserve(3, 5)
    assert error.value.orig.sqlstate == "23P01"  # mapped to 409 RESERVATION_CONFLICT


@postgres
def test_identity_flow_works_on_the_migrated_schema(engine):
    """US-01 to US-04 end to end: the module's other tests use SQLite tables built from the ORM models."""
    with engine.begin() as conn:
        manager_id = _add_user(conn, "manager@campus.edu.tr", Role.FLEET_MANAGER)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _session():
        with factory.begin() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_session] = _session
    client = TestClient(app)
    manager = {"Authorization": f"Bearer {issue_token(manager_id, Role.FLEET_MANAGER)}"}

    created = client.post("/api/v1/users", headers=manager, json={
        "email": "mert.kaya@campus.edu.tr", "fullName": "Mert Kaya", "role": "STAFF", "password": "demo1234"})
    assert created.status_code == 201
    login = client.post("/api/v1/auth/login", json={"email": "mert.kaya@campus.edu.tr", "password": "demo1234"})
    assert login.status_code == 200
    driver = {"Authorization": f"Bearer {login.json()['accessToken']}"}
    licenses = f"/api/v1/drivers/{created.json()['id']}/licenses"

    added = client.post(licenses, headers=driver, json={
        "licenseClass": "B", "licenseNumber": f"TR-{uuid4().hex[:8]}", "issuedAt": "2024-01-01",
        "expiresAt": (date.today() + timedelta(days=365)).isoformat()})
    assert added.status_code == 201
    verified = client.post(f"{licenses}/{added.json()['id']}/verify", headers=manager)
    assert verified.status_code == 200
    assert client.get(f"/api/v1/drivers/{created.json()['id']}", headers=driver).json()["canDrive"] is True
