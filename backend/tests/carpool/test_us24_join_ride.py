"""US-24 acceptance tests: join a shared ride while a seat is free."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.identity.models import UserModel
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.db import Base, get_session
from app.shared.security import Role, issue_token

DRIVER = UUID("5a8c3e10-0000-4000-8000-000000000001")
RIDER = UUID("5a8c3e10-0000-4000-8000-000000000002")
KONYA = UUID("9c2b0000-0000-4000-8000-00000000c042")
VEHICLE = UUID("0b6f1c2a-0000-4000-8000-000000000102")
START = datetime(2026, 11, 12, 7, 0, tzinfo=UTC)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    session.add_all(
        [
            UserModel(
                id=DRIVER, email="elif@example.com", full_name="Elif Demir", role="STAFF", password_hash="x"
            ),
            UserModel(
                id=RIDER, email="can@example.com", full_name="Can Yilmaz", role="STAFF", password_hash="x"
            ),
            LocationModel(id=KONYA, name="Konya Campus", city="Konya", distance_km_from_base=200),
        ]
    )
    session.commit()

    def fleet(db, vehicle_id):
        del db
        if vehicle_id != VEHICLE:
            return None
        return VehicleSummaryDTO(
            id=VEHICLE, plate="06 FS 102", type="MINIBUS", seat_count=9, odometer_km=84210, status="AVAILABLE"
        )

    monkeypatch.setattr("app.modules.vehicle.api.get_vehicle", fleet)
    app = create_app()

    def override():
        yield session

    app.dependency_overrides[get_session] = override
    with TestClient(app) as test_client:
        test_client.db = session  # type: ignore[attr-defined]
        yield test_client
    session.close()


def _ride(session, seats_needed: int = 7) -> UUID:
    reservation_id = uuid4()
    session.add(
        ReservationModel(
            id=reservation_id,
            vehicle_id=VEHICLE,
            requester_id=DRIVER,
            destination_id=KONYA,
            purpose="Laboratory visit",
            start_at=START,
            end_at=START + timedelta(hours=2),
            estimated_km=400,
            seats_needed=seats_needed,
            allow_ride_sharing=True,
            status="CONFIRMED",
            created_at=START,
        )
    )
    session.commit()
    return reservation_id


def _join(client: TestClient, reservation_id: UUID):
    return client.post(
        f"/api/v1/reservations/{reservation_id}/passengers",
        headers={"Authorization": f"Bearer {issue_token(RIDER, Role.STAFF)}"},
    )


def test_a_free_seat_adds_the_passenger_and_decreases_seats_available(client: TestClient) -> None:
    reservation_id = _ride(client.db, seats_needed=7)  # type: ignore[attr-defined]
    response = _join(client, reservation_id)
    assert response.status_code == 201
    body = response.json()
    assert body["seatsAvailable"] == 1
    assert body["passengers"][0]["fullName"] == "Can Yilmaz"
    assert body["passengers"][0]["userId"] == str(RIDER)


def test_a_full_ride_returns_seat_capacity_exceeded(client: TestClient) -> None:
    reservation_id = _ride(client.db, seats_needed=9)  # type: ignore[attr-defined]
    response = _join(client, reservation_id)
    assert response.status_code == 422
    assert response.json()["code"] == "SEAT_CAPACITY_EXCEEDED"


def test_joining_twice_returns_already_joined(client: TestClient) -> None:
    reservation_id = _ride(client.db, seats_needed=7)  # type: ignore[attr-defined]
    client.db.add(  # type: ignore[attr-defined]
        RidePassengerModel(reservation_id=reservation_id, user_id=RIDER, joined_at=START)
    )
    client.db.commit()  # type: ignore[attr-defined]
    response = _join(client, reservation_id)
    assert response.status_code == 409
    assert response.json()["code"] == "ALREADY_JOINED"


def test_joining_requires_a_token(client: TestClient) -> None:
    reservation_id = _ride(client.db)  # type: ignore[attr-defined]
    response = client.post(f"/api/v1/reservations/{reservation_id}/passengers")
    assert response.status_code == 401
