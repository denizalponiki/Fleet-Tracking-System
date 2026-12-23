"""Tests for the reservation public facade used by handover (SD-5, SD-6)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.modules.identity.models import UserModel
from app.modules.reservation import api as reservation_api
from app.modules.reservation.api import ReservationSummaryDTO
from app.modules.reservation.models import LocationModel, ReservationModel
from app.shared.db import Base
from app.shared.problems import DomainError
from app.shared.security import Role, hash_password

DRIVER_ID = UUID("5a8c3e10-0000-4000-8000-000000000001")
VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000102")
KONYA_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")
START = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)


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


def _create(session: Session, status: str = "CONFIRMED") -> UUID:
    reservation_id = uuid4()
    session.add(
        ReservationModel(
            id=reservation_id,
            vehicle_id=VEHICLE_ID,
            requester_id=DRIVER_ID,
            destination_id=KONYA_ID,
            purpose="Field trip",
            start_at=START,
            end_at=START + timedelta(hours=6),
            estimated_km=400,
            seats_needed=7,
            allow_ride_sharing=True,
            status=status,
            created_at=START,
        )
    )
    session.commit()
    return reservation_id


def test_get_reservation_returns_summary_dto_or_none(db_session: Session) -> None:
    assert reservation_api.get_reservation(db_session, uuid4()) is None

    reservation_id = _create(db_session, "CONFIRMED")
    summary = reservation_api.get_reservation(db_session, reservation_id)
    assert summary == ReservationSummaryDTO(
        id=reservation_id,
        vehicle_id=VEHICLE_ID,
        requester_id=DRIVER_ID,
        status="CONFIRMED",
        estimated_km=400,
        start_at=START,
    )


def test_activate_reservation_transitions_confirmed_to_active(db_session: Session) -> None:
    reservation_id = _create(db_session, "CONFIRMED")
    updated = reservation_api.activate_reservation(db_session, reservation_id)
    assert updated.status == "ACTIVE"
    assert reservation_api.get_reservation(db_session, reservation_id) == updated


def test_activate_reservation_unknown_id_raises_404(db_session: Session) -> None:
    with pytest.raises(DomainError) as exc:
        reservation_api.activate_reservation(db_session, uuid4())
    assert (exc.value.status, exc.value.code) == (404, "NOT_FOUND")


@pytest.mark.parametrize("status", ["ACTIVE", "COMPLETED", "CANCELLED"])
def test_activate_reservation_invalid_state_raises_409(db_session: Session, status: str) -> None:
    reservation_id = _create(db_session, status)
    with pytest.raises(DomainError) as exc:
        reservation_api.activate_reservation(db_session, reservation_id)
    assert (exc.value.status, exc.value.code) == (409, "INVALID_RESERVATION_STATE")
    assert reservation_api.get_reservation(db_session, reservation_id).status == status


def test_complete_reservation_transitions_active_to_completed(db_session: Session) -> None:
    reservation_id = _create(db_session, "ACTIVE")
    updated = reservation_api.complete_reservation(db_session, reservation_id)
    assert updated.status == "COMPLETED"
    assert reservation_api.get_reservation(db_session, reservation_id) == updated


def test_complete_reservation_unknown_id_raises_404(db_session: Session) -> None:
    with pytest.raises(DomainError) as exc:
        reservation_api.complete_reservation(db_session, uuid4())
    assert (exc.value.status, exc.value.code) == (404, "NOT_FOUND")


@pytest.mark.parametrize("status", ["CONFIRMED", "COMPLETED", "CANCELLED"])
def test_complete_reservation_invalid_state_raises_409(db_session: Session, status: str) -> None:
    reservation_id = _create(db_session, status)
    with pytest.raises(DomainError) as exc:
        reservation_api.complete_reservation(db_session, reservation_id)
    assert (exc.value.status, exc.value.code) == (409, "INVALID_RESERVATION_STATE")
    assert reservation_api.get_reservation(db_session, reservation_id).status == status
