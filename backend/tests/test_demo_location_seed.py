"""PostgreSQL integration test for the canonical destination seed (US-47)."""
import os

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app.modules.reservation.api import list_locations
from scripts.seed_demo_identity import seed_locations


def test_seed_locations_matches_catalog_and_is_idempotent():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    if not (make_url(url).database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must name a disposable database ending with _test")
    engine = create_engine(url)
    try:
        with engine.connect() as connection, connection.begin():
            # Temporary table shadows any real location table; no persistent rows are modified.
            connection.execute(text(
                "CREATE TEMP TABLE location (id uuid PRIMARY KEY, name text UNIQUE NOT NULL, "
                "city text NOT NULL, distance_km_from_base integer NOT NULL) ON COMMIT DROP"
            ))
            with Session(bind=connection) as session:
                seed_locations(session)
                seed_locations(session)
                rows = session.execute(text(
                    "SELECT id, name, city, distance_km_from_base FROM location ORDER BY name"
                )).all()
                expected = sorted(
                    [(item.id, item.name, item.city, item.distance_km_from_base)
                     for item in list_locations()], key=lambda row: row[1]
                )
                assert [tuple(row) for row in rows] == expected
                assert len(rows) == 3
                session.execute(text("UPDATE location SET distance_km_from_base = 1"))
                with pytest.raises(ValueError, match="Conflicting existing demo location"):
                    seed_locations(session)
    finally:
        engine.dispose()
