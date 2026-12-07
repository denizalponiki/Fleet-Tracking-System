"""US-19 · Recommend safe vehicles for a trip. One test covers each acceptance criterion."""

from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from app.modules.identity import api as identity_api
from app.modules.identity.domain import DriverEligibilityDTO
from app.modules.maintenance import api as maintenance_api
from app.modules.maintenance.api import MaintenanceFinding, TripMaintenance
from app.modules.reservation import repository
from app.modules.reservation.repository import ReservationWindow
from app.modules.reservation.service import recommend
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.api import VehicleSummaryDTO
from app.shared.db import get_session
from app.shared.security import Role, issue_token

IST = ZoneInfo("Europe/Istanbul")
START = datetime(2026, 11, 12, 8, 0, tzinfo=IST)
END = datetime(2026, 11, 13, 19, 0, tzinfo=IST)
DRIVER = UUID("5a8c3e10-0000-4000-8000-000000000001")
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


def _clear_maintenance(*_args, **_kwargs) -> TripMaintenance:
    return TripMaintenance()


@pytest.fixture(autouse=True)
def _reset_windows():
    repository.clear()
    yield
    repository.clear()


@pytest.fixture
def fleet(monkeypatch):
    vehicles = [
        _vehicle(SAFE_ID, plate="06 FS 102"),
        _vehicle(DUE_ID, plate="06 FS 101"),
        _vehicle(SMALL_ID, seats=5, plate="06 FS 103"),
        _vehicle(BUSY_ID, plate="06 FS 104"),
    ]
    monkeypatch.setattr(vehicle_api, "list_vehicles", lambda session=None: vehicles)
    monkeypatch.setattr(identity_api, "check_driver_eligibility", _eligible)
    monkeypatch.setattr(maintenance_api, "assess_for_trip", _clear_maintenance)
    return vehicles


def _recommend(**overrides):
    values = {
        "driver_id": DRIVER,
        "start_at": START,
        "end_at": END,
        "seats": 7,
        "estimated_km": 400,
        "destination_id": UUID("9c2b0000-0000-4000-8000-00000000c042"),
    }
    values.update(overrides)
    return recommend(**values)


def test_ac1_only_vehicles_that_pass_every_rule_are_recommended(fleet, monkeypatch):
    repository.add_window(ReservationWindow(BUSY_ID, START, END))

    def maintenance(vehicle_id, estimated_km, end_at):
        del estimated_km, end_at
        if vehicle_id == DUE_ID:
            return TripMaintenance(
                blocks=(MaintenanceFinding("MAINTENANCE_DUE", "Oil change is too close for this trip."),)
            )
        return TripMaintenance()

    monkeypatch.setattr(maintenance_api, "assess_for_trip", maintenance)
    result = _recommend()
    recommended_ids = {item.vehicle.id for item in result.recommended}
    blocked_ids = {item.vehicle.id for item in result.blocked}
    assert recommended_ids == {SAFE_ID}
    assert blocked_ids == {DUE_ID, SMALL_ID, BUSY_ID}
    assert result.destination_id is not None
    assert result.seats == 7
    assert result.estimated_km == 400


def test_ac2_maintenance_too_close_is_blocked(fleet, monkeypatch):
    def maintenance(vehicle_id, estimated_km, end_at):
        del estimated_km, end_at
        if vehicle_id == DUE_ID:
            return TripMaintenance(
                blocks=(MaintenanceFinding("MAINTENANCE_DUE_SOON", "Service falls inside the trip buffer."),)
            )
        return TripMaintenance()

    monkeypatch.setattr(maintenance_api, "assess_for_trip", maintenance)
    result = _recommend()
    due = next(item for item in result.blocked if item.vehicle.id == DUE_ID)
    assert [reason.code for reason in due.reasons] == ["MAINTENANCE_DUE_SOON"]
    assert DUE_ID not in {item.vehicle.id for item in result.recommended}


def test_ac2_maintenance_due_is_blocked(fleet, monkeypatch):
    def maintenance(vehicle_id, estimated_km, end_at):
        del estimated_km, end_at
        if vehicle_id == DUE_ID:
            return TripMaintenance(
                blocks=(MaintenanceFinding("MAINTENANCE_DUE", "Oil change is due before the trip ends."),)
            )
        return TripMaintenance()

    monkeypatch.setattr(maintenance_api, "assess_for_trip", maintenance)
    result = _recommend()
    due = next(item for item in result.blocked if item.vehicle.id == DUE_ID)
    assert due.reasons[0].code == "MAINTENANCE_DUE"


def test_ac3_fewer_seats_than_requested_is_blocked(fleet):
    result = _recommend(seats=7)
    small = next(item for item in result.blocked if item.vehicle.id == SMALL_ID)
    assert small.reasons[0].code == "INSUFFICIENT_SEATS"
    assert "5 seats" in small.reasons[0].message
    assert "7 are needed" in small.reasons[0].message


def test_ac4_vehicle_already_reserved_in_the_period_is_blocked(fleet):
    repository.add_window(ReservationWindow(BUSY_ID, START + timedelta(hours=2), END))
    result = _recommend()
    busy = next(item for item in result.blocked if item.vehicle.id == BUSY_ID)
    assert busy.reasons[0].code == "CALENDAR_CONFLICT"
    assert BUSY_ID not in {item.vehicle.id for item in result.recommended}


def test_back_to_back_reservation_is_not_a_calendar_conflict(fleet):
    repository.add_window(ReservationWindow(BUSY_ID, START - timedelta(hours=2), START))
    result = _recommend()
    assert BUSY_ID in {item.vehicle.id for item in result.recommended}


def _auth(role: Role = Role.STAFF) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(DRIVER, role)}"}


@pytest.fixture
def recommendation_client(app):
    def _override_session():
        yield None

    app.dependency_overrides[get_session] = _override_session
    from fastapi.testclient import TestClient

    return TestClient(app)


def test_recommendations_endpoint_returns_the_contract_shape(recommendation_client, fleet, monkeypatch):
    monkeypatch.setattr(maintenance_api, "assess_for_trip", _clear_maintenance)
    response = recommendation_client.get(
        "/api/v1/vehicles/recommendations",
        params={
            "startAt": START.isoformat(),
            "endAt": END.isoformat(),
            "seats": 7,
            "estimatedKm": 400,
            "destinationId": "9c2b0000-0000-4000-8000-00000000c042",
        },
        headers=_auth(),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["query"]["seats"] == 7
    assert body["query"]["estimatedKm"] == 400
    assert body["query"]["destinationId"] == "9c2b0000-0000-4000-8000-00000000c042"
    assert {item["vehicle"]["id"] for item in body["recommended"]} == {
        str(SAFE_ID),
        str(DUE_ID),
        str(BUSY_ID),
    }
    blocked = {item["vehicle"]["id"]: item["reasons"][0]["code"] for item in body["blocked"]}
    assert blocked == {str(SMALL_ID): "INSUFFICIENT_SEATS"}


def test_default_stubs_do_not_invent_vehicles_or_maintenance_blocks():
    assert vehicle_api.list_vehicles() == []
    assert maintenance_api.assess_for_trip(SAFE_ID, 400, END).blocks == ()


def test_ineligible_driver_is_not_recommended(fleet, monkeypatch):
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
    result = _recommend(seats=1)
    assert result.recommended == ()
    assert all(any(reason.code == "LICENSE_CLASS_MISMATCH" for reason in item.reasons) for item in result.blocked)


def test_recommendations_without_a_token_are_unauthorized(recommendation_client):
    response = recommendation_client.get(
        "/api/v1/vehicles/recommendations",
        params={"startAt": START.isoformat(), "endAt": END.isoformat(), "seats": 1, "estimatedKm": 10},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
