"""T-26.2 (#203): POST /reservations/{reservationId}/pickup (US-26).

The route, validation and error handlers are real. The database and the reservation, vehicle and
identity modules are replaced through FastAPI dependency overrides, so no PostgreSQL is needed.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.modules.handover import adapters, router
from app.modules.handover.domain import (
    ChecklistItemResult,
    HandoverType,
    ensure_can_pick_up,
    ensure_known_unique_codes,
)
from app.modules.handover.models import HandoverItemModel, HandoverRecordModel
from app.modules.handover.repository import HandoverRepository
from app.modules.handover.service import ReservationInfo, UserInfo, VehicleInfo
from app.shared.problems import DomainError
from app.shared.security import Role, issue_token

RESERVATION_ID = UUID("3f6a0000-0000-4000-8000-0000000000a1")
VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000102")
DRIVER_ID = UUID("5a8c3e10-0000-4000-8000-000000000001")
URL = f"/api/v1/reservations/{RESERVATION_ID}/pickup"
ALL_CODES = ("TIRES", "LIGHTS", "DOCUMENTS", "CLEANLINESS")


class FakeModules:
    """Stands in for reservation/api.py, vehicle/api.py and identity/api.py."""

    def __init__(
        self,
        reservation_status: str = "CONFIRMED",
        vehicle_odometer_km: int = 59450,
        start_at: datetime | None = None,
    ) -> None:
        self.reservations = {
            RESERVATION_ID: ReservationInfo(
                id=RESERVATION_ID,
                vehicle_id=VEHICLE_ID,
                requester_id=DRIVER_ID,
                status=reservation_status,
                estimated_km=400,
                start_at=start_at or datetime.now(UTC),
            )
        }
        self.vehicles = {
            VEHICLE_ID: VehicleInfo(id=VEHICLE_ID, odometer_km=vehicle_odometer_km, status="AVAILABLE")
        }
        self.activated: list[UUID] = []
        self.vehicle_status: dict[UUID, tuple[str, str, UUID]] = {}
        self.odometer: dict[UUID, int] = {}

    def get_reservation(self, reservation_id: UUID) -> ReservationInfo | None:
        return self.reservations.get(reservation_id)

    def activate_reservation(self, reservation_id: UUID) -> None:
        self.activated.append(reservation_id)

    def get_vehicle(self, vehicle_id: UUID) -> VehicleInfo | None:
        return self.vehicles.get(vehicle_id)

    def change_vehicle_status(
        self, vehicle_id: UUID, to_status: str, *, reason: str, changed_by: UUID
    ) -> None:
        self.vehicle_status[vehicle_id] = (to_status, reason, changed_by)

    def update_odometer(self, vehicle_id: UUID, odometer_km: int) -> None:
        self.odometer[vehicle_id] = odometer_km

    def get_user(self, user_id: UUID) -> UserInfo:
        return UserInfo(id=user_id, full_name="Elif Demir")


class FakeStore:
    def __init__(self) -> None:
        self.saved: list[HandoverRecordModel] = []

    def add(self, record: HandoverRecordModel) -> HandoverRecordModel:
        self.saved.append(record)
        return record


@pytest.fixture
def modules() -> FakeModules:
    return FakeModules()


@pytest.fixture
def store() -> FakeStore:
    return FakeStore()


@pytest.fixture
def api(app, client, modules, store):
    app.dependency_overrides[router.get_other_modules] = lambda: modules
    app.dependency_overrides[router.get_store] = lambda: store
    yield client
    app.dependency_overrides.clear()


def _auth(user_id: UUID = DRIVER_ID, role: Role = Role.STAFF) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, role)}"}


def _body(**changes: object) -> dict[str, object]:
    """The openapi.yaml recordPickup example."""
    body: dict[str, object] = {
        "odometerKm": 59450,
        "fuelLevelPercent": 90,
        "items": [
            {"code": "TIRES", "ok": True},
            {"code": "LIGHTS", "ok": True},
            {"code": "DOCUMENTS", "ok": True},
            {"code": "CLEANLINESS", "ok": False, "note": "Stain on the rear seat"},
        ],
    }
    body.update(changes)
    return body


def _assert_problem(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    problem = response.json()
    assert problem["code"] == code
    return problem


def _assert_nothing_changed(modules: FakeModules, store: FakeStore) -> None:
    assert store.saved == []
    assert modules.activated == []
    assert modules.vehicle_status == {}
    assert modules.odometer == {}


# ------------------------------------------------------------------ success (AC1)


def test_pickup_returns_the_handover_record(api, modules, store):
    response = api.post(URL, json=_body(notes="Keys handed over"), headers=_auth())

    assert response.status_code == 201, response.text
    body = response.json()
    UUID(body["id"])
    assert body["reservationId"] == str(RESERVATION_ID)
    assert body["type"] == "PICKUP"
    assert body["odometerKm"] == 59450
    assert body["fuelLevelPercent"] == 90
    assert body["items"][3] == {"code": "CLEANLINESS", "ok": False, "note": "Stain on the rear seat"}
    assert body["items"][0] == {"code": "TIRES", "ok": True}
    assert body["notes"] == "Keys handed over"
    assert body["recordedBy"] == {"id": str(DRIVER_ID), "fullName": "Elif Demir"}
    assert body["recordedAt"]


def test_pickup_activates_the_reservation_and_puts_the_vehicle_in_use(api, modules, store):
    api.post(URL, json=_body(odometerKm=59500), headers=_auth())

    assert modules.activated == [RESERVATION_ID]
    assert modules.vehicle_status == {VEHICLE_ID: ("IN_USE", "Pickup", DRIVER_ID)}
    assert modules.odometer == {VEHICLE_ID: 59500}
    [record] = store.saved
    assert record.type == "PICKUP"
    assert record.recorded_by == DRIVER_ID
    assert [item.code for item in record.items] == list(ALL_CODES)


def test_higher_mileage_than_recorded_is_accepted(api):
    assert api.post(URL, json=_body(odometerKm=59500), headers=_auth()).status_code == 201


def test_fleet_manager_can_pick_up_for_the_driver(api, modules):
    response = api.post(URL, json=_body(), headers=_auth(uuid4(), Role.FLEET_MANAGER))
    assert response.status_code == 201, response.text
    assert modules.activated == [RESERVATION_ID]


# ------------------------------------------------------------------ who and what


def test_no_token_gives_401(api, modules, store):
    _assert_problem(api.post(URL, json=_body()), 401, "UNAUTHORIZED")
    _assert_nothing_changed(modules, store)


def test_another_staff_member_gets_403(api, modules, store):
    _assert_problem(api.post(URL, json=_body(), headers=_auth(uuid4())), 403, "FORBIDDEN")
    _assert_nothing_changed(modules, store)


def test_unknown_reservation_gives_404(api, modules, store):
    url = f"/api/v1/reservations/{uuid4()}/pickup"
    _assert_problem(api.post(url, json=_body(), headers=_auth()), 404, "NOT_FOUND")
    _assert_nothing_changed(modules, store)


def test_missing_vehicle_gives_404(api, modules, store):
    modules.vehicles.clear()
    _assert_problem(api.post(URL, json=_body(), headers=_auth()), 404, "NOT_FOUND")
    _assert_nothing_changed(modules, store)


def test_malformed_reservation_id_gives_400(api):
    response = api.post("/api/v1/reservations/not-a-uuid/pickup", json=_body(), headers=_auth())
    _assert_problem(response, 400, "VALIDATION_ERROR")


# ------------------------------------------------------------------ reservation state (409)


@pytest.mark.parametrize("status", ["ACTIVE", "COMPLETED", "CANCELLED"])
def test_only_a_confirmed_reservation_can_be_picked_up(app, client, store, status):
    modules = FakeModules(reservation_status=status)
    app.dependency_overrides[router.get_other_modules] = lambda: modules
    app.dependency_overrides[router.get_store] = lambda: store
    try:
        problem = _assert_problem(
            client.post(URL, json=_body(), headers=_auth()), 409, "INVALID_RESERVATION_STATE"
        )
    finally:
        app.dependency_overrides.clear()
    assert status in problem["detail"]
    _assert_nothing_changed(modules, store)


# ------------------------------------------------------------------ business rules (422, T-26.3)


def test_missing_required_item_gives_422(api, modules, store):
    body = _body(items=[{"code": "DOCUMENTS", "ok": True}, {"code": "CLEANLINESS", "ok": True}])
    problem = _assert_problem(api.post(URL, json=body, headers=_auth()), 422, "CHECKLIST_INCOMPLETE")
    assert problem["detail"] == "Required items not checked: TIRES, LIGHTS."
    _assert_nothing_changed(modules, store)


def test_lower_mileage_than_recorded_gives_422(api, modules, store):
    problem = _assert_problem(
        api.post(URL, json=_body(odometerKm=59000), headers=_auth()), 422, "ODOMETER_DECREASED"
    )
    assert "59,000" in problem["detail"] and "59,450" in problem["detail"]
    _assert_nothing_changed(modules, store)


# ------------------------------------------------------------------ request validation (400)


def test_duplicate_checklist_item_gives_400(api, modules, store):
    items = [{"code": code, "ok": True} for code in ALL_CODES] + [{"code": "TIRES", "ok": False}]
    problem = _assert_problem(
        api.post(URL, json=_body(items=items), headers=_auth()), 400, "VALIDATION_ERROR"
    )
    assert problem["errors"] == [{"field": "items", "message": "Checklist item sent more than once: TIRES."}]
    _assert_nothing_changed(modules, store)


def test_unknown_checklist_item_gives_400(api, modules, store):
    items = [{"code": code, "ok": True} for code in ALL_CODES] + [{"code": "WIPERS", "ok": True}]
    problem = _assert_problem(
        api.post(URL, json=_body(items=items), headers=_auth()), 400, "VALIDATION_ERROR"
    )
    assert problem["errors"] == [{"field": "items", "message": "Unknown checklist item: WIPERS."}]
    _assert_nothing_changed(modules, store)


@pytest.mark.parametrize("changes", [{"fuelLevelPercent": 101}, {"fuelLevelPercent": -1}, {"odometerKm": -5}])
def test_out_of_range_numbers_give_400(api, modules, store, changes):
    _assert_problem(api.post(URL, json=_body(**changes), headers=_auth()), 400, "VALIDATION_ERROR")
    _assert_nothing_changed(modules, store)


# ------------------------------------------------------------------ domain rules (unit)


def test_known_unique_codes_pass():
    ensure_known_unique_codes(HandoverType.PICKUP, [ChecklistItemResult(code, ok=True) for code in ALL_CODES])


@pytest.mark.parametrize("status", ["ACTIVE", "COMPLETED", "CANCELLED"])
def test_ensure_can_pick_up_rejects_other_states(status):
    with pytest.raises(DomainError) as exc:
        ensure_can_pick_up(status)
    assert (exc.value.status, exc.value.code) == (409, "INVALID_RESERVATION_STATE")


# ------------------------------------------------------------------ repository (SQLite)


def test_repository_stores_the_record_with_its_items():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    tables = [HandoverRecordModel.__table__, HandoverItemModel.__table__]
    HandoverRecordModel.metadata.create_all(engine, tables=tables)
    with Session(engine) as session:
        record = HandoverRecordModel(
            reservation_id=RESERVATION_ID,
            type="PICKUP",
            odometer_km=59450,
            fuel_level_percent=90,
            recorded_by=DRIVER_ID,
            items=[HandoverItemModel(code=code, ok=True) for code in ALL_CODES],
        )
        HandoverRepository(session).add(record)
        session.commit()

    with Session(engine) as session:
        [saved] = session.query(HandoverRecordModel).all()
        assert saved.recorded_at is not None
        assert sorted(item.code for item in saved.items) == sorted(ALL_CODES)


# ------------------------------------------------------------------ adapters (agreed api.py signatures)


class _Dto:
    def __init__(self, **values: object) -> None:
        self.__dict__.update(values)


START = datetime(2026, 12, 25, 8, 0, tzinfo=UTC)


def test_adapters_call_the_agreed_module_functions(monkeypatch):
    calls: list[tuple] = []
    session = object()
    reservation_dto = _Dto(
        id=RESERVATION_ID,
        vehicle_id=VEHICLE_ID,
        requester_id=DRIVER_ID,
        status="CONFIRMED",
        estimated_km=400,
        start_at=START,
    )
    monkeypatch.setattr(
        adapters.reservation_api, "get_reservation", lambda s, rid: reservation_dto, raising=False
    )
    monkeypatch.setattr(
        adapters.reservation_api,
        "activate_reservation",
        lambda s, rid: calls.append(("activate", s, rid)),
        raising=False,
    )
    monkeypatch.setattr(
        adapters.vehicle_api,
        "get_vehicle",
        lambda s, vid: _Dto(id=vid, odometer_km=59450, status="AVAILABLE"),
        raising=False,
    )
    monkeypatch.setattr(
        adapters.vehicle_api,
        "change_vehicle_status",
        lambda s, vid, to_status, *, reason, changed_by: calls.append(
            ("status", s, vid, to_status, reason, changed_by)
        ),
        raising=False,
    )
    monkeypatch.setattr(
        adapters.vehicle_api,
        "update_odometer",
        lambda s, vid, km: calls.append(("odometer", s, vid, km)),
        raising=False,
    )
    monkeypatch.setattr(
        adapters.identity_api, "get_user_summary", lambda s, uid: _Dto(id=uid, full_name="Elif Demir")
    )

    modules = adapters.ModuleAdapters(session)  # type: ignore[arg-type]

    assert modules.get_reservation(RESERVATION_ID) == ReservationInfo(
        id=RESERVATION_ID,
        vehicle_id=VEHICLE_ID,
        requester_id=DRIVER_ID,
        status="CONFIRMED",
        estimated_km=400,
        start_at=START,
    )
    assert modules.get_vehicle(VEHICLE_ID) == VehicleInfo(
        id=VEHICLE_ID, odometer_km=59450, status="AVAILABLE"
    )
    assert modules.get_user(DRIVER_ID) == UserInfo(id=DRIVER_ID, full_name="Elif Demir")
    modules.activate_reservation(RESERVATION_ID)
    modules.change_vehicle_status(VEHICLE_ID, "IN_USE", reason="Pickup", changed_by=DRIVER_ID)
    modules.update_odometer(VEHICLE_ID, 59500)
    assert calls == [
        ("activate", session, RESERVATION_ID),
        ("status", session, VEHICLE_ID, "IN_USE", "Pickup", DRIVER_ID),
        ("odometer", session, VEHICLE_ID, 59500),
    ]


def test_adapters_return_none_or_404_for_missing_rows(monkeypatch):
    monkeypatch.setattr(adapters.reservation_api, "get_reservation", lambda s, rid: None, raising=False)
    monkeypatch.setattr(adapters.vehicle_api, "get_vehicle", lambda s, vid: None, raising=False)
    monkeypatch.setattr(adapters.identity_api, "get_user_summary", lambda s, uid: None)
    modules = adapters.ModuleAdapters(object())  # type: ignore[arg-type]

    assert modules.get_reservation(RESERVATION_ID) is None
    assert modules.get_vehicle(VEHICLE_ID) is None
    with pytest.raises(DomainError) as exc:
        modules.get_user(DRIVER_ID)
    assert exc.value.code == "NOT_FOUND"


# ------------------------------------------------------------------ limits: pickup time and mileage jump


@pytest.fixture
def pickup_at(app, client, store):
    """Submit a pickup for a reservation that starts after the given time."""

    def _pickup_at(starts_in: timedelta):
        modules = FakeModules(start_at=datetime.now(UTC) + starts_in)
        app.dependency_overrides[router.get_other_modules] = lambda: modules
        app.dependency_overrides[router.get_store] = lambda: store
        return client.post(URL, json=_body(), headers=_auth()), modules

    yield _pickup_at
    app.dependency_overrides.clear()


@pytest.mark.parametrize("starts_in", [timedelta(days=3), timedelta(hours=2, minutes=1)])
def test_pickup_long_before_the_trip_gives_409(pickup_at, store, starts_in):
    response, modules = pickup_at(starts_in)
    problem = _assert_problem(response, 409, "INVALID_RESERVATION_STATE")
    assert problem["detail"] == "The vehicle can be picked up at most 2 hours before the reservation starts."
    _assert_nothing_changed(modules, store)


@pytest.mark.parametrize("starts_in", [timedelta(hours=1, minutes=59), timedelta(0), timedelta(hours=-3)])
def test_pickup_shortly_before_or_after_the_start_is_accepted(pickup_at, starts_in):
    response, modules = pickup_at(starts_in)
    assert response.status_code == 201, response.text
    assert modules.activated == [RESERVATION_ID]


@pytest.mark.parametrize("odometer_km", [9_999_999, 594_500, 69_451])
def test_implausible_pickup_mileage_gives_400(api, modules, store, odometer_km):
    response = api.post(URL, json=_body(odometerKm=odometer_km), headers=_auth())
    problem = _assert_problem(response, 400, "VALIDATION_ERROR")
    assert problem["errors"][0]["field"] == "odometerKm"
    assert f"{odometer_km:,}" in problem["detail"] and "59,450" in problem["detail"]
    _assert_nothing_changed(modules, store)


def test_largest_accepted_pickup_mileage_jump(api):
    assert api.post(URL, json=_body(odometerKm=69_450), headers=_auth()).status_code == 201
