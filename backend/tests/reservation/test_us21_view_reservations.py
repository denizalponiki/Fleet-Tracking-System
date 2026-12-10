"""US-21 acceptance tests: a person sees the reservations they may open."""

from datetime import UTC, datetime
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

STAFF = UUID("5a8c3e10-0000-4000-8000-000000000001")
OTHER = UUID("5a8c3e10-0000-4000-8000-000000000002")
MANAGER = UUID("5a8c3e10-0000-4000-8000-000000000003")
KONYA = UUID("9c2b0000-0000-4000-8000-00000000c042")
START = datetime(2026, 11, 12, 7, 0, tzinfo=UTC)
END = datetime(2026, 11, 12, 9, 0, tzinfo=UTC)


VEHICLE = UUID("0b6f1c2a-0000-4000-8000-000000000102")


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    session.add_all(
        [
            UserModel(
                id=STAFF, email="elif@example.com", full_name="Elif Demir", role="STAFF", password_hash="x"
            ),
            UserModel(
                id=OTHER, email="can@example.com", full_name="Can Yilmaz", role="STAFF", password_hash="x"
            ),
            UserModel(
                id=MANAGER,
                email="ayse@example.com",
                full_name="Ayse Kaya",
                role="FLEET_MANAGER",
                password_hash="x",
            ),
            LocationModel(id=KONYA, name="Konya Campus", city="Konya", distance_km_from_base=200),
        ]
    )
    own = _reservation(STAFF)
    joined = _reservation(OTHER)
    hidden = _reservation(OTHER)
    session.add_all([own, joined, hidden])
    session.flush()
    session.add(RidePassengerModel(reservation_id=joined.id, user_id=STAFF, joined_at=START))
    session.commit()
    ids = {"own": own.id, "joined": joined.id, "hidden": hidden.id}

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
        test_client.ids = ids  # type: ignore[attr-defined]
        yield test_client
    session.close()


def _reservation(requester: UUID) -> ReservationModel:
    return ReservationModel(
        id=uuid4(),
        vehicle_id=VEHICLE,
        requester_id=requester,
        destination_id=KONYA,
        purpose="Laboratory visit",
        start_at=START,
        end_at=END,
        estimated_km=400,
        seats_needed=7,
        allow_ride_sharing=True,
        status="CONFIRMED",
        created_at=START,
    )


def _auth(user_id: UUID, role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, role)}"}


def test_staff_sees_own_reservations_and_rides_they_joined(client: TestClient) -> None:
    response = client.get("/api/v1/reservations", headers=_auth(STAFF, Role.STAFF))
    assert response.status_code == 200
    body = response.json()
    found = {item["id"] for item in body["content"]}
    assert str(client.ids["own"]) in found  # type: ignore[attr-defined]
    assert str(client.ids["joined"]) in found  # type: ignore[attr-defined]
    assert str(client.ids["hidden"]) not in found  # type: ignore[attr-defined]
    joined = next(item for item in body["content"] if item["id"] == str(client.ids["joined"]))  # type: ignore[attr-defined]
    assert joined["passengers"][0]["fullName"] == "Elif Demir"


def test_fleet_manager_sees_every_reservation(client: TestClient) -> None:
    response = client.get("/api/v1/reservations", headers=_auth(MANAGER, Role.FLEET_MANAGER))
    assert response.status_code == 200
    found = {item["id"] for item in response.json()["content"]}
    assert found == {str(value) for value in client.ids.values()}  # type: ignore[attr-defined]


def test_staff_opening_someone_elses_reservation_is_forbidden(client: TestClient) -> None:
    hidden = client.ids["hidden"]  # type: ignore[attr-defined]
    response = client.get(f"/api/v1/reservations/{hidden}", headers=_auth(STAFF, Role.STAFF))
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_staff_can_open_a_ride_they_joined(client: TestClient) -> None:
    joined = client.ids["joined"]  # type: ignore[attr-defined]
    response = client.get(f"/api/v1/reservations/{joined}", headers=_auth(STAFF, Role.STAFF))
    assert response.status_code == 200
    assert response.json()["requester"]["fullName"] == "Can Yilmaz"


def test_missing_reservation_is_not_found(client: TestClient) -> None:
    response = client.get(f"/api/v1/reservations/{uuid4()}", headers=_auth(MANAGER, Role.FLEET_MANAGER))
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


def test_listing_requires_a_token(client: TestClient) -> None:
    response = client.get("/api/v1/reservations")
    assert response.status_code == 401


def test_unknown_status_filter_returns_400_validation_error(client: TestClient) -> None:
    response = client.get("/api/v1/reservations?status=FOO", headers=_auth(STAFF, Role.STAFF))
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_valid_status_filter_matches_reservations(client: TestClient) -> None:
    response = client.get("/api/v1/reservations?status=CONFIRMED", headers=_auth(STAFF, Role.STAFF))
    assert response.status_code == 200
    assert len(response.json()["content"]) == 2
