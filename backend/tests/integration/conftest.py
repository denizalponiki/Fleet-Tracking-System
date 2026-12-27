"""US-51 · Integration tests against a real PostgreSQL database (T-51.1).

Every test gets a database built by the real Alembic migrations and loaded with the demo seed,
and talks to the whole application through the API with the production unit of work
(`get_session`), so the modules, the SQL and the database constraints are tested together.

Run them on their own with a disposable database whose name ends with `_test`:

    TEST_DATABASE_URL=postgresql+psycopg://fleet:fleet@localhost:5432/fleet_test uv run pytest -m integration

Without TEST_DATABASE_URL they are skipped, so the unit test run stays database-free.
"""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from app.main import create_app
from app.shared import db
from app.shared.config import get_settings
from scripts.seed_demo_identity import seed, seed_fleet, seed_locations

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
SEED_PASSWORD = "integration-demo-password"
ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"

VEHICLE_102 = "0b6f1c2a-0000-4000-8000-000000000102"  # minibus, 59,450 km, oil change due at 60,000 km
CHECKLIST = [{"code": code, "ok": True} for code in ("TIRES", "LIGHTS", "DOCUMENTS", "CLEANLINESS")]


def pytest_collection_modifyitems(items):
    """Every test in this folder is an integration test: `pytest -m integration` selects them."""
    here = Path(__file__).parent
    for item in items:
        if here in Path(str(item.fspath)).parents:
            item.add_marker(pytest.mark.integration)


def _reset_caches() -> None:
    get_settings.cache_clear()
    db.get_engine.cache_clear()
    db._session_factory.cache_clear()


@dataclass
class Api:
    """The application on a fresh, seeded PostgreSQL database."""

    client: TestClient
    engine: Engine

    def login(self, handle: str) -> dict[str, str]:
        response = self.client.post(
            "/api/v1/auth/login", json={"email": f"{handle}@fleetsync.example", "password": SEED_PASSWORD}
        )
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['accessToken']}"}

    def get(self, path: str, headers: dict, **params: Any):
        return self.client.get(f"/api/v1{path}", headers=headers, params=params or None)

    def post(self, path: str, headers: dict, body: dict | None = None):
        return self.client.post(f"/api/v1{path}", headers=headers, json=body)

    def scalar(self, sql: str, **params: Any):
        """Read the database directly, outside the API, to check what was really stored."""
        with self.engine.connect() as conn:
            return conn.scalar(text(sql), params)

    def location_id(self, name: str, headers: dict) -> str:
        body = self.get("/locations", headers).json()
        rows = body["content"] if isinstance(body, dict) else body
        return next(row["id"] for row in rows if row["name"].startswith(name))


@pytest.fixture
def api(monkeypatch) -> Iterator[Api]:
    if TEST_DATABASE_URL is None:
        pytest.skip("TEST_DATABASE_URL is not set")
    if not (make_url(TEST_DATABASE_URL).database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must name a disposable database ending with _test")

    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    _reset_caches()
    config = Config(str(ALEMBIC_INI))
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    engine = create_engine(TEST_DATABASE_URL)
    with Session(engine) as session, session.begin():
        seed(session, SEED_PASSWORD)
        seed_locations(session)
        seed_fleet(session)

    with TestClient(create_app()) as client:
        yield Api(client=client, engine=engine)

    engine.dispose()
    db.get_engine().dispose()
    command.downgrade(config, "base")
    _reset_caches()


def trip_window(hours: int = 10) -> tuple[str, str]:
    """A trip starting 1 to 2 hours from now: pickup opens 2 hours before the start (#375)."""
    start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(hours=2)
    return start.isoformat(), (start + timedelta(hours=hours)).isoformat()


def reservation(
    destination_id: str, start: str, end: str, *, vehicle_id: str = VEHICLE_102, km: int = 100
) -> dict:
    return {
        "vehicleId": vehicle_id,
        "destinationId": destination_id,
        "purpose": "Integration test trip",
        "startAt": start,
        "endAt": end,
        "estimatedKm": km,
        "seatsNeeded": 1,
        "allowRideSharing": False,
    }
