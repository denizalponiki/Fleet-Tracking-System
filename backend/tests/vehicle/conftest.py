"""Fixtures of the vehicle tests: a SQLite database with maintenance rules, and an API client on it."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.maintenance.models import MaintenanceRuleModel
from app.shared.db import Base, get_session


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        session.add_all(
            [
                MaintenanceRuleModel(
                    code="OIL_CHANGE",
                    name="Oil",
                    interval_km=10000,
                    interval_months=12,
                    warn_km=1000,
                    warn_days=30,
                ),
                MaintenanceRuleModel(code="INSPECTION", name="Inspection", interval_months=24, warn_days=30),
                MaintenanceRuleModel(code="OLD_RULE", name="Switched off", interval_km=1, active=False),
            ]
        )
        session.commit()
        yield session
    engine.dispose()


@pytest.fixture
def api(session: Session):
    def _session():
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise

    app = create_app()
    app.dependency_overrides[get_session] = _session
    return TestClient(app)
