"""Exercise the seed on the migrated PostgreSQL schema; opt in with a disposable test DB."""
import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app.modules.maintenance.api import assess_for_trip
from scripts.seed_demo_identity import seed, seed_fleet, seed_locations


def test_demo_fleet_on_migrated_postgresql(monkeypatch):
    from alembic import command
    from alembic.config import Config
    from pathlib import Path
    from app.shared.config import get_settings

    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    if not (make_url(url).database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must name a disposable database ending with _test")
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    engine = create_engine(url)
    try:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        with Session(engine) as session, session.begin():
            for _ in range(2):
                seed(session, "test-demo-password")
                seed_locations(session)
                seed_fleet(session)
            assert session.scalar(text("SELECT count(*) FROM vehicle")) == 3
            assert session.scalar(text("SELECT count(*) FROM location")) == 3
            assert session.scalar(text("SELECT count(*) FROM maintenance_plan")) == 9
            end = datetime.now(UTC) + timedelta(days=1)
            blocked = UUID("0b6f1c2a-0000-4000-8000-000000000101")
            recommended = UUID("0b6f1c2a-0000-4000-8000-000000000102")
            assert assess_for_trip(session, blocked, 400, end).blocks
            assert not assess_for_trip(session, recommended, 400, end).blocks
            assert assess_for_trip(session, recommended, 400, end).warnings
            assert session.scalar(text("SELECT seat_count FROM vehicle WHERE plate='06 FS 103'")) == 5
            session.execute(text("UPDATE vehicle SET odometer_km=60020 WHERE plate='06 FS 102'"))
            seed_fleet(session)
            assert session.scalar(text("SELECT odometer_km FROM vehicle WHERE plate='06 FS 102'")) == 60020
    finally:
        engine.dispose()
        command.downgrade(config, "base")
        get_settings.cache_clear()
