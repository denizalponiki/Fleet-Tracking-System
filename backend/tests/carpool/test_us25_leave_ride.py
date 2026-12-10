"""US-25 acceptance tests: a passenger can leave before the trip starts."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.modules.identity.models import UserModel
from app.modules.reservation import api as reservation_api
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


def _ride(session, status: str) -> UUID:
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
            seats_needed=7,
            allow_ride_sharing=True,
            status=status,
            created_at=START,
        )
    )
    session.add(RidePassengerModel(reservation_id=reservation_id, user_id=RIDER, joined_at=START))
    session.commit()
    return reservation_id


def _leave(client: TestClient, reservation_id: UUID):
    return client.delete(
        f"/api/v1/reservations/{reservation_id}/passengers/{RIDER}",
        headers={"Authorization": f"Bearer {issue_token(RIDER, Role.STAFF)}"},
    )


def test_a_passenger_leaves_a_confirmed_ride_and_frees_a_seat(client: TestClient) -> None:
    reservation_id = _ride(client.db, "CONFIRMED")  # type: ignore[attr-defined]
    before = reservation_api.seats_available(client.db, reservation_id)  # type: ignore[attr-defined]
    response = _leave(client, reservation_id)
    assert response.status_code == 204
    after = reservation_api.seats_available(client.db, reservation_id)  # type: ignore[attr-defined]
    assert after == before + 1
    assert after == 2


def test_a_passenger_cannot_leave_an_active_ride(client: TestClient) -> None:
    reservation_id = _ride(client.db, "ACTIVE")  # type: ignore[attr-defined]
    before = reservation_api.seats_available(client.db, reservation_id)  # type: ignore[attr-defined]
    response = _leave(client, reservation_id)
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_RESERVATION_STATE"
    assert reservation_api.seats_available(client.db, reservation_id) == before  # type: ignore[attr-defined]
