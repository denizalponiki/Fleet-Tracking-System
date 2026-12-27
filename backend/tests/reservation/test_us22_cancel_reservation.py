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
from app.modules.reservation.models import LocationModel, ReservationModel, RidePassengerModel
from app.modules.reservation.repository import period_is_free
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.db import Base, get_session
from app.shared.security import Role, issue_token

OWNER = UUID("5a8c3e10-0000-4000-8000-000000000001")
OTHER = UUID("5a8c3e10-0000-4000-8000-000000000002")
KONYA = UUID("9c2b0000-0000-4000-8000-00000000c042")
VEHICLE = UUID("0b6f1c2a-0000-4000-8000-000000000102")
MISSING_VEHICLE = UUID("0b6f1c2a-0000-4000-8000-000000000999")
START = datetime(2026, 11, 12, 7, 0, tzinfo=UTC)
END = START + timedelta(hours=2)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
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


def _reservation(session, status: str, *, vehicle_id: UUID = VEHICLE) -> ReservationModel:
    row = ReservationModel(
        id=uuid4(),
        vehicle_id=vehicle_id,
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


def _cancel(
    client: TestClient,
    reservation_id: UUID,
    user_id: UUID = OWNER,
    reason: str | None = "The visit was postponed.",
):
    payload = {"reason": reason} if reason is not None else None
    return client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers={"Authorization": f"Bearer {issue_token(user_id, Role.STAFF)}"},
        json=payload,
    )


def test_owner_cancels_a_confirmed_reservation_and_frees_the_period(client: TestClient) -> None:
    row = _reservation(client.db, "CONFIRMED")  # type: ignore[attr-defined]
    assert period_is_free(client.db, VEHICLE, START, END) is False  # type: ignore[attr-defined]
    response = _cancel(client, row.id, reason="The visit was postponed.")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "CANCELLED"
    assert body["cancelReason"] == "The visit was postponed."
    assert row.cancel_reason == "The visit was postponed."
    assert period_is_free(client.db, VEHICLE, START, END) is True  # type: ignore[attr-defined]

    fetched = client.get(
        f"/api/v1/reservations/{row.id}",
        headers={"Authorization": f"Bearer {issue_token(OWNER, Role.STAFF)}"},
    )
    assert fetched.status_code == 200
    assert fetched.json()["cancelReason"] == "The visit was postponed."


def test_cancel_response_includes_passengers_and_subtracts_seats(client: TestClient) -> None:
    row = _reservation(client.db, "CONFIRMED")  # type: ignore[attr-defined]
    client.db.add(  # type: ignore[attr-defined]
        RidePassengerModel(reservation_id=row.id, user_id=OTHER, joined_at=START)
    )
    client.db.commit()  # type: ignore[attr-defined]
    response = _cancel(client, row.id)
    assert response.status_code == 200
    body = response.json()
    assert body["seatsAvailable"] == 1
    assert len(body["passengers"]) == 1
    assert body["passengers"][0]["fullName"] == "Can Yilmaz"


def test_missing_vehicle_returns_404_instead_of_invented_vehicle(client: TestClient) -> None:
    row = _reservation(client.db, "CONFIRMED", vehicle_id=MISSING_VEHICLE)  # type: ignore[attr-defined]
    response = _cancel(client, row.id)
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


def test_an_active_reservation_cannot_be_cancelled(client: TestClient) -> None:
    row = _reservation(client.db, "ACTIVE")  # type: ignore[attr-defined]
    response = _cancel(client, row.id)
    assert response.status_code == 409
    assert response.json()["code"] == "RESERVATION_NOT_CANCELLABLE"
    assert "picked up" in response.json()["detail"]
    assert row.status == "ACTIVE"


def test_cancelling_twice_reports_already_cancelled(client: TestClient) -> None:
    row = _reservation(client.db, "CANCELLED")  # type: ignore[attr-defined]
    response = _cancel(client, row.id)
    assert response.status_code == 409
    assert response.json()["code"] == "RESERVATION_NOT_CANCELLABLE"
    assert response.json()["detail"] == "The reservation is already cancelled."


def test_other_staff_cannot_cancel_but_fleet_manager_can(client: TestClient) -> None:
    row = _reservation(client.db, "CONFIRMED")  # type: ignore[attr-defined]
    forbidden = _cancel(client, row.id, user_id=OTHER)
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "FORBIDDEN"

    assert _cancel(client, uuid4()).status_code == 404

    manager_cancel = client.post(
        f"/api/v1/reservations/{row.id}/cancel",
        headers={"Authorization": f"Bearer {issue_token(OTHER, Role.FLEET_MANAGER)}"},
        json={"reason": "Vehicle reassigned"},
    )
    assert manager_cancel.status_code == 200
    assert manager_cancel.json()["status"] == "CANCELLED"
    assert manager_cancel.json()["cancelReason"] == "Vehicle reassigned"
