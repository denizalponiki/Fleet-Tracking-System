"""US-19 · Recommend safe vehicles for a trip. One test covers each acceptance criterion."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.modules.identity import api as identity_api
from app.modules.identity.domain import DriverEligibilityDTO
from app.modules.identity.models import UserModel
from app.modules.maintenance import api as maintenance_api
from app.modules.maintenance.api import MaintenanceFinding, TripMaintenance
from app.modules.reservation.domain import as_utc
from app.modules.reservation.models import LocationModel, ReservationModel
from app.modules.reservation.service import recommend
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.db import Base, get_session
from app.shared.security import Role, hash_password, issue_token

IST = ZoneInfo("Europe/Istanbul")
START = datetime(2026, 11, 12, 8, 0, tzinfo=IST)
END = datetime(2026, 11, 13, 19, 0, tzinfo=IST)
DRIVER = UUID("5a8c3e10-0000-4000-8000-000000000001")
KONYA_ID = UUID("9c2b0000-0000-4000-8000-00000000c042")
SAFE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000102")
DUE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000101")
SMALL_ID = UUID("0b6f1c2a-0000-4000-8000-000000000103")
BUSY_ID = UUID("0b6f1c2a-0000-4000-8000-000000000104")


def _vehicle(
    vehicle_id: UUID, *, seats: int = 9, status: str = "AVAILABLE", plate: str = "06 FS 102"
) -> VehicleSummaryDTO:
    return VehicleSummaryDTO(
        id=vehicle_id,
        plate=plate,
        type="MINIBUS" if seats > 5 else "SEDAN",
        seat_count=seats,
        odometer_km=10000,
        status=status,
        required_license_class="B",
    )


def _eligible(*_args, **_kwargs) -> DriverEligibilityDTO:
    return DriverEligibilityDTO(driver_id=DRIVER, vehicle_id=_args[2], eligible=True, reasons=[])


def _clear_maintenance(session, vehicle_id, estimated_km, end_at) -> TripMaintenance:
    del session, vehicle_id, estimated_km, end_at
    return TripMaintenance()


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    session.add(
        UserModel(
            id=DRIVER,
            email="elif.demir@campus.edu.tr",
            full_name="Elif Demir",
            role=Role.STAFF.value,
            password_hash=hash_password("demo1234"),
        )
    )
    session.add(LocationModel(id=KONYA_ID, name="Konya Campus", city="Konya", distance_km_from_base=200))
    session.commit()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def _reserve(
    session: Session,
    vehicle_id: UUID,
    start_at: datetime,
    end_at: datetime,
    *,
    status: str = "CONFIRMED",
) -> None:
    session.add(
        ReservationModel(
            id=uuid4(),
            vehicle_id=vehicle_id,
            requester_id=DRIVER,
            destination_id=KONYA_ID,
            purpose="Field trip",
            start_at=as_utc(start_at),
            end_at=as_utc(end_at),
            estimated_km=400,
            seats_needed=7,
            allow_ride_sharing=True,
            status=status,
            created_at=datetime.now(UTC),
        )
    )
    session.commit()


@pytest.fixture
def fleet(monkeypatch):
    vehicles = [
        _vehicle(SAFE_ID, plate="06 FS 102"),
        _vehicle(DUE_ID, plate="06 FS 101"),
        _vehicle(SMALL_ID, seats=5, plate="06 FS 103"),
        _vehicle(BUSY_ID, plate="06 FS 104"),
    ]
    monkeypatch.setattr(vehicle_api, "list_vehicles", lambda session: vehicles)
    monkeypatch.setattr(identity_api, "check_driver_eligibility", _eligible)
    monkeypatch.setattr(maintenance_api, "assess_for_trip", _clear_maintenance)
    return vehicles


def _recommend(session: Session, **overrides):
    values = {
        "session": session,
        "driver_id": DRIVER,
        "start_at": START,
        "end_at": END,
        "seats": 7,
        "estimated_km": 400,
        "destination_id": KONYA_ID,
    }
    values.update(overrides)
    return recommend(**values)


def test_ac1_only_vehicles_that_pass_every_rule_are_recommended(
    db_session: Session, fleet, monkeypatch
):
    _reserve(db_session, BUSY_ID, START, END)

    def maintenance(session, vehicle_id, estimated_km, end_at):
        del session, estimated_km, end_at
        if vehicle_id == DUE_ID:
            return TripMaintenance(
                blocks=(MaintenanceFinding("MAINTENANCE_DUE", "Oil change is too close for this trip."),)
            )
        return TripMaintenance()

    monkeypatch.setattr(maintenance_api, "assess_for_trip", maintenance)
    result = _recommend(db_session)
    recommended_ids = {item.vehicle.id for item in result.recommended}
    blocked_ids = {item.vehicle.id for item in result.blocked}
    assert recommended_ids == {SAFE_ID}
    assert blocked_ids == {DUE_ID, SMALL_ID, BUSY_ID}
    assert result.destination_id is not None
    assert result.seats == 7
    assert result.estimated_km == 400


def test_ac2_maintenance_too_close_is_blocked(db_session: Session, fleet, monkeypatch):
    def maintenance(session, vehicle_id, estimated_km, end_at):
        del session, estimated_km, end_at
        if vehicle_id == DUE_ID:
            return TripMaintenance(
                blocks=(MaintenanceFinding("MAINTENANCE_DUE_SOON", "Service falls inside the trip buffer."),)
            )
        return TripMaintenance()

    monkeypatch.setattr(maintenance_api, "assess_for_trip", maintenance)
    result = _recommend(db_session)
    due = next(item for item in result.blocked if item.vehicle.id == DUE_ID)
    assert [reason.code for reason in due.reasons] == ["MAINTENANCE_DUE_SOON"]
    assert DUE_ID not in {item.vehicle.id for item in result.recommended}


def test_ac2_maintenance_due_is_blocked(db_session: Session, fleet, monkeypatch):
    def maintenance(session, vehicle_id, estimated_km, end_at):
        del session, estimated_km, end_at
        if vehicle_id == DUE_ID:
            return TripMaintenance(
                blocks=(MaintenanceFinding("MAINTENANCE_DUE", "Oil change is due before the trip ends."),)
            )
        return TripMaintenance()

    monkeypatch.setattr(maintenance_api, "assess_for_trip", maintenance)
    result = _recommend(db_session)
    due = next(item for item in result.blocked if item.vehicle.id == DUE_ID)
    assert due.reasons[0].code == "MAINTENANCE_DUE"


def test_ac3_fewer_seats_than_requested_is_blocked(db_session: Session, fleet):
    result = _recommend(db_session, seats=7)
    small = next(item for item in result.blocked if item.vehicle.id == SMALL_ID)
    assert small.reasons[0].code == "INSUFFICIENT_SEATS"
    assert "5 seats" in small.reasons[0].message
    assert "7 are needed" in small.reasons[0].message


def test_ac4_vehicle_already_reserved_in_the_period_is_blocked(db_session: Session, fleet):
    _reserve(db_session, BUSY_ID, START + timedelta(hours=2), END)
    result = _recommend(db_session)
    busy = next(item for item in result.blocked if item.vehicle.id == BUSY_ID)
    assert busy.reasons[0].code == "CALENDAR_CONFLICT"
    assert BUSY_ID not in {item.vehicle.id for item in result.recommended}


def test_cancelled_reservation_does_not_block_vehicle(db_session: Session, fleet):
    _reserve(db_session, BUSY_ID, START, END, status="CANCELLED")
    result = _recommend(db_session)
    assert BUSY_ID in {item.vehicle.id for item in result.recommended}


def test_back_to_back_reservation_is_not_a_calendar_conflict(db_session: Session, fleet):
    _reserve(db_session, BUSY_ID, START - timedelta(hours=2), START)
    result = _recommend(db_session)
    assert BUSY_ID in {item.vehicle.id for item in result.recommended}


def _auth(role: Role = Role.STAFF) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(DRIVER, role)}"}


@pytest.fixture
def recommendation_client(app, db_session: Session):
    def _override_session():
        yield db_session

    app.dependency_overrides[get_session] = _override_session
    return TestClient(app)


def test_recommendations_endpoint_returns_the_contract_shape(
    recommendation_client: TestClient, fleet, monkeypatch
):
    monkeypatch.setattr(maintenance_api, "assess_for_trip", _clear_maintenance)
    response = recommendation_client.get(
        "/api/v1/vehicles/recommendations",
        params={
            "startAt": START.isoformat(),
            "endAt": END.isoformat(),
            "seats": 7,
            "estimatedKm": 400,
            "destinationId": str(KONYA_ID),
        },
        headers=_auth(),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["query"]["seats"] == 7
    assert body["query"]["estimatedKm"] == 400
    assert body["query"]["destinationId"] == str(KONYA_ID)
    assert {item["vehicle"]["id"] for item in body["recommended"]} == {
        str(SAFE_ID),
        str(DUE_ID),
        str(BUSY_ID),
    }
    blocked = {item["vehicle"]["id"]: item["reasons"][0]["code"] for item in body["blocked"]}
    assert blocked == {str(SMALL_ID): "INSUFFICIENT_SEATS"}


def test_mixed_naive_and_aware_timestamps_do_not_crash(recommendation_client: TestClient, fleet):
    ok = recommendation_client.get(
        "/api/v1/vehicles/recommendations",
        params={
            "startAt": "2026-11-12T08:00:00",
            "endAt": "2026-11-12T18:00:00+03:00",
            "seats": 1,
            "estimatedKm": 50,
        },
        headers=_auth(),
    )
    assert ok.status_code == 200

    bad = recommendation_client.get(
        "/api/v1/vehicles/recommendations",
        params={
            "startAt": "2026-11-12T18:00:00",
            "endAt": "2026-11-12T08:00:00+03:00",
            "seats": 1,
            "estimatedKm": 50,
        },
        headers=_auth(),
    )
    assert bad.status_code == 400
    assert bad.json()["code"] == "VALIDATION_ERROR"


def test_ineligible_driver_is_not_recommended(db_session: Session, fleet, monkeypatch):
    monkeypatch.setattr(
        identity_api,
        "check_driver_eligibility",
        lambda *args, **kwargs: DriverEligibilityDTO(
            driver_id=DRIVER,
            vehicle_id=args[2],
            eligible=False,
            reasons=[],
        ),
    )
    result = _recommend(db_session, seats=1)
    assert result.recommended == ()
    assert all(any(reason.code == "LICENSE_CLASS_MISMATCH" for reason in item.reasons) for item in result.blocked)


def test_recommendations_without_a_token_are_unauthorized(recommendation_client: TestClient):
    response = recommendation_client.get(
        "/api/v1/vehicles/recommendations",
        params={"startAt": START.isoformat(), "endAt": END.isoformat(), "seats": 1, "estimatedKm": 10},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
