"""US-22 acceptance tests: cancelling a confirmed reservation frees the vehicle."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.identity.models import UserModel
from app.modules.reservation.models import LocationModel, ReservationModel
from app.modules.reservation.repository import period_is_free
from app.shared.db import Base, get_session
from app.shared.security import Role, issue_token

OWNER = UUID("5a8c3e10-0000-4000-8000-000000000001")
OTHER = UUID("5a8c3e10-0000-4000-8000-000000000002")
KONYA = UUID("9c2b0000-0000-4000-8000-00000000c042")
VEHICLE = UUID("0b6f1c2a-0000-4000-8000-000000000102")
START = datetime(2026, 11, 12, 7, 0, tzinfo=UTC)
END = START + timedelta(hours=2)


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    session.add_all(
        [
            UserModel(
                id=OWNER, email="elif@example.com", full_name="Elif Demir", role="STAFF", password_hash="x"
            ),
            UserModel(
                id=OTHER, email="can@example.com", full_name="Can Yilmaz", role="STAFF", password_hash="x"
            ),
            LocationModel(id=KONYA, name="Konya Campus", city="Konya", distance_km_from_base=200),
        ]
    )
    session.commit()
    app = create_app()

    def override():
        yield session

    app.dependency_overrides[get_session] = override
    with TestClient(app) as test_client:
        test_client.db = session  # type: ignore[attr-defined]
        yield test_client
    session.close()


def _reservation(session, status: str) -> ReservationModel:
    row = ReservationModel(
        id=uuid4(),
        vehicle_id=VEHICLE,
        requester_id=OWNER,
        destination_id=KONYA,
        purpose="Laboratory visit",
        start_at=START,
        end_at=END,
        estimated_km=400,
        seats_needed=7,
        allow_ride_sharing=True,
        status=status,
        created_at=START,
    )
    session.add(row)
    session.commit()
    return row


def _cancel(client: TestClient, reservation_id: UUID, user_id: UUID = OWNER):
    return client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers={"Authorization": f"Bearer {issue_token(user_id, Role.STAFF)}"},
        json={"reason": "The visit was postponed."},
    )


def test_owner_cancels_a_confirmed_reservation_and_frees_the_period(client: TestClient) -> None:
    row = _reservation(client.db, "CONFIRMED")  # type: ignore[attr-defined]
    assert period_is_free(client.db, VEHICLE, START, END) is False  # type: ignore[attr-defined]
    response = _cancel(client, row.id)
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    assert period_is_free(client.db, VEHICLE, START, END) is True  # type: ignore[attr-defined]


def test_an_active_reservation_cannot_be_cancelled(client: TestClient) -> None:
    row = _reservation(client.db, "ACTIVE")  # type: ignore[attr-defined]
    response = _cancel(client, row.id)
    assert response.status_code == 409
    assert response.json()["code"] == "RESERVATION_NOT_CANCELLABLE"
    assert row.status == "ACTIVE"
