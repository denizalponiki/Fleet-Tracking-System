"""US-23 acceptance tests: find a shared ride leaving within the tolerance."""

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
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.db import Base, get_session
from app.shared.security import Role, issue_token

DRIVER = UUID("5a8c3e10-0000-4000-8000-000000000001")
RIDER = UUID("5a8c3e10-0000-4000-8000-000000000002")
KONYA = UUID("9c2b0000-0000-4000-8000-00000000c042")
VEHICLE = UUID("0b6f1c2a-0000-4000-8000-000000000102")
DEPART = datetime(2026, 11, 12, 7, 0, tzinfo=UTC)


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


def _add(
    session,
    *,
    start: datetime,
    seats_needed: int = 7,
    sharing: bool = True,
    status: str = "CONFIRMED",
) -> None:
    session.add(
        ReservationModel(
            id=uuid4(),
            vehicle_id=VEHICLE,
            requester_id=DRIVER,
            destination_id=KONYA,
            purpose="Laboratory visit",
            start_at=start,
            end_at=start + timedelta(hours=2),
            estimated_km=400,
            seats_needed=seats_needed,
            allow_ride_sharing=sharing,
            status=status,
            created_at=DEPART,
        )
    )
    session.commit()


def _matches(client: TestClient) -> list[dict]:
    response = client.get(
        "/api/v1/rides/matches",
        params={"destinationId": str(KONYA), "departAt": DEPART.isoformat(), "seats": 1},
        headers={"Authorization": f"Bearer {issue_token(RIDER, Role.STAFF)}"},
    )
    assert response.status_code == 200
    return response.json()


def test_same_destination_thirty_minutes_later_with_a_free_seat_is_returned(client: TestClient) -> None:
    _add(client.db, start=DEPART + timedelta(minutes=30))  # type: ignore[attr-defined]
    matches = _matches(client)
    assert len(matches) == 1
    assert matches[0]["departureDiffMinutes"] == 30
    assert matches[0]["seatsAvailable"] == 2
    assert matches[0]["driver"]["fullName"] == "Elif Demir"
    assert matches[0]["destination"]["name"] == "Konya Campus"


def test_a_ride_thirty_one_minutes_later_is_not_returned(client: TestClient) -> None:
    _add(client.db, start=DEPART + timedelta(minutes=31))  # type: ignore[attr-defined]
    assert _matches(client) == []


def test_a_full_ride_or_a_closed_ride_is_not_returned(client: TestClient) -> None:
    _add(client.db, start=DEPART + timedelta(minutes=10), seats_needed=9)  # type: ignore[attr-defined]
    _add(client.db, start=DEPART + timedelta(minutes=10), sharing=False)  # type: ignore[attr-defined]
    assert _matches(client) == []


@pytest.mark.parametrize("status", ["ACTIVE", "COMPLETED", "CANCELLED"])
def test_non_confirmed_rides_are_not_returned(client: TestClient, status: str) -> None:
    _add(client.db, start=DEPART + timedelta(minutes=10), status=status)  # type: ignore[attr-defined]
    assert _matches(client) == []


def test_matching_requires_a_token(client: TestClient) -> None:
    response = client.get(
        "/api/v1/rides/matches",
        params={"destinationId": str(KONYA), "departAt": DEPART.isoformat()},
    )
    assert response.status_code == 401
