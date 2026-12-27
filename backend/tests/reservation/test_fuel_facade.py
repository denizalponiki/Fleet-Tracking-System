"""Tests for reservation_api.has_reservation_at used by fuel anomaly detection (US-31)."""

from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.modules.identity.models import UserModel
from app.modules.reservation import api as reservation_api
from app.modules.reservation.models import LocationModel, ReservationModel
from app.shared.db import Base
from app.shared.security import Role, hash_password

DRIVER_ID = UUID("5a8c3e10-0000-4000-8000-000000000001")
VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000102")
OTHER_VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000199")
KONYA_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")
START = datetime(2026, 12, 23, 8, 0, tzinfo=UTC)
END = datetime(2026, 12, 23, 14, 0, tzinfo=UTC)
ISTANBUL = timezone(timedelta(hours=3))


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    session.add_all(
        [
            UserModel(
                id=DRIVER_ID,
                email="elif.demir@campus.edu.tr",
                full_name="Elif Demir",
                role=Role.STAFF.value,
                password_hash=hash_password("demo1234"),
            ),
            LocationModel(id=KONYA_ID, name="Konya Campus", city="Konya", distance_km_from_base=200),
        ]
    )
    session.commit()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def _create(
    session: Session,
    *,
    status: str = "CONFIRMED",
    vehicle_id: UUID = VEHICLE_ID,
    start_at: datetime = START,
    end_at: datetime = END,
) -> UUID:
    reservation_id = uuid4()
    session.add(
        ReservationModel(
            id=reservation_id,
            vehicle_id=vehicle_id,
            requester_id=DRIVER_ID,
            destination_id=KONYA_ID,
            purpose="Field trip",
            start_at=start_at,
            end_at=end_at,
            estimated_km=400,
            seats_needed=4,
            allow_ride_sharing=True,
            status=status,
            created_at=start_at,
        )
    )
    session.commit()
    return reservation_id


@pytest.mark.parametrize("status", ["CONFIRMED", "COMPLETED"])
def test_confirmed_and_completed_cover_inclusive_bounds(db_session: Session, status: str) -> None:
    _create(db_session, status=status)

    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START - timedelta(hours=2)) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START - timedelta(hours=1)) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START + timedelta(hours=2)) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, END) is True
    assert (
        reservation_api.has_reservation_at(db_session, VEHICLE_ID, START - timedelta(hours=2, seconds=1))
        is False
    )
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, END + timedelta(seconds=1)) is False


def test_active_covers_late_return_after_end_at(db_session: Session) -> None:
    _create(db_session, status="ACTIVE")

    assert (
        reservation_api.has_reservation_at(db_session, VEHICLE_ID, START - timedelta(hours=2, seconds=1))
        is False
    )
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START - timedelta(hours=2)) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, END) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, END + timedelta(hours=5)) is True


def test_cancelled_reservation_is_ignored(db_session: Session) -> None:
    _create(db_session, status="CANCELLED")

    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START + timedelta(hours=1)) is False


def test_different_vehicle_and_no_reservations_return_false(db_session: Session) -> None:
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START + timedelta(hours=1)) is False

    _create(db_session, status="ACTIVE", vehicle_id=OTHER_VEHICLE_ID)
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START + timedelta(hours=1)) is False


def test_non_utc_aware_datetime_is_normalized(db_session: Session) -> None:
    _create(db_session, status="CONFIRMED")

    # 09:00+03:00 == 06:00Z (start_at - 2h pickup window), 17:00+03:00 == 14:00Z (exact end_at)
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, datetime(2026, 12, 23, 9, 0, tzinfo=ISTANBUL)) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, datetime(2026, 12, 23, 17, 0, tzinfo=ISTANBUL)) is True
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, datetime(2026, 12, 23, 8, 59, 59, tzinfo=ISTANBUL)) is False
    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, datetime(2026, 12, 23, 17, 0, 1, tzinfo=ISTANBUL)) is False


def test_multiple_reservations_matches_any_valid_one(db_session: Session) -> None:
    _create(db_session, status="CANCELLED", start_at=START, end_at=END)
    _create(
        db_session,
        status="COMPLETED",
        start_at=START + timedelta(days=1),
        end_at=END + timedelta(days=1),
    )

    assert reservation_api.has_reservation_at(db_session, VEHICLE_ID, START + timedelta(hours=1)) is False
    assert (
        reservation_api.has_reservation_at(db_session, VEHICLE_ID, START + timedelta(days=1, hours=2)) is True
    )
