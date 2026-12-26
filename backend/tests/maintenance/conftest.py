"""Fixtures of the maintenance tests: a SQLite database with the default rules, and an API client on it."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.maintenance import router, service
from app.modules.maintenance.models import MaintenancePlanModel, MaintenanceRuleModel
from app.modules.vehicle.models import VehicleModel
from app.shared.db import Base, get_session

# The maintenance module and its tests share this moment, so a run around midnight cannot see two dates.
NOW = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)  # 12:00 in Istanbul
TODAY = NOW.date()


class _FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "datetime", _FixedClock)
    monkeypatch.setattr(router, "datetime", _FixedClock)


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        for code, name, km, months, warn_km, warn_days in [
            ("OIL_CHANGE", "Periodic oil service", 10000, 12, 1000, 30),
            ("TIRE_LIFE", "Tyre life", 40000, 48, 2000, 60),
            ("INSPECTION", "Periodic vehicle inspection", None, 24, None, 30),
        ]:
            session.add(
                MaintenanceRuleModel(
                    code=code,
                    name=name,
                    interval_km=km,
                    interval_months=months,
                    warn_km=warn_km,
                    warn_days=warn_days,
                )
            )
        session.commit()
        yield session
    engine.dispose()


@pytest.fixture
def api(session: Session):
    def _session():
        yield session
        session.commit()

    app = create_app()
    app.dependency_overrides[get_session] = _session
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def add_vehicle(session: Session) -> Callable[..., UUID]:
    """Add a vehicle with plans: `add_vehicle(39900, OIL_CHANGE=(30000, date(2026, 3, 2)))`."""

    def _add(odometer_km: int, plate: str = "06 FS 101", **plans: tuple[int, date]) -> UUID:
        vehicle = VehicleModel(
            plate=plate,
            vehicle_type="MINIBUS",
            seat_count=9,
            fuel_type="DIESEL",
            tank_capacity_liters=Decimal(90),
            required_license_class="B",
            odometer_km=odometer_km,
            status="AVAILABLE",
        )
        session.add(vehicle)
        session.flush()
        for code, (last_km, last_date) in plans.items():
            rule_id = session.scalar(select(MaintenanceRuleModel.id).where(MaintenanceRuleModel.code == code))
            session.add(
                MaintenancePlanModel(
                    vehicle_id=vehicle.id,
                    rule_id=rule_id,
                    last_service_km=last_km,
                    last_service_date=last_date,
                )
            )
        session.commit()
        return vehicle.id

    return _add
