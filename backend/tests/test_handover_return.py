"""T-27.1 (#205), T-27.2 (#206), T-27.3 (#207): POST /reservations/{reservationId}/return (US-27).

The route, validation and error handlers are real. The database and the reservation, vehicle,
identity and maintenance modules are replaced through FastAPI dependency overrides.
"""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from app.modules.handover import router
from app.modules.handover.domain import final_vehicle_status, return_status_reason
from app.modules.handover.events import TripCompletedEvent
from app.modules.handover.models import HandoverRecordModel
from app.modules.handover.service import AlertInfo, ReservationInfo, TripEvaluation, UserInfo, VehicleInfo
from app.shared.security import Role, issue_token

RESERVATION_ID = UUID("3f6a0000-0000-4000-8000-0000000000a1")
VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000102")
DRIVER_ID = UUID("5a8c3e10-0000-4000-8000-000000000001")
URL = f"/api/v1/reservations/{RESERVATION_ID}/return"
ITEMS = [{"code": code, "ok": True} for code in ("TIRES", "LIGHTS", "DOCUMENTS", "CLEANLINESS")]
OIL_ALERT = AlertInfo(
    id=UUID("8a7b0000-0000-4000-8000-0000000000d1"),
    vehicle_id=VEHICLE_ID,
    plate="06 FS 102",
    rule_code="OIL_CHANGE",
    level="DUE",
    status="OPEN",
    message="10,000 km service is due (60,000 km). The vehicle has been moved to maintenance.",
    odometer_km_at_alert=60020,
    created_at=datetime(2026, 11, 13, 15, 40, 1, tzinfo=UTC),
    resolved_at=None,
)


class FakeModules:
    def __init__(self, status: str = "ACTIVE", any_rule_due: bool = False) -> None:
        self.reservation = ReservationInfo(
            id=RESERVATION_ID,
            vehicle_id=VEHICLE_ID,
            requester_id=DRIVER_ID,
            status=status,
            estimated_km=400,
            start_at=datetime.now(UTC),
        )
        self.evaluation = TripEvaluation(
            any_rule_due=any_rule_due, alerts=(OIL_ALERT,) if any_rule_due else ()
        )
        self.calls: list[tuple] = []
        self.events: list[TripCompletedEvent] = []

    def get_reservation(self, reservation_id: UUID) -> ReservationInfo | None:
        return self.reservation if reservation_id == RESERVATION_ID else None

    def activate_reservation(self, reservation_id: UUID) -> None:  # pragma: no cover - pickup only
        self.calls.append(("activate", reservation_id))

    def get_vehicle(self, vehicle_id: UUID) -> VehicleInfo | None:  # pragma: no cover - pickup only
        return VehicleInfo(id=vehicle_id, odometer_km=59450, status="IN_USE")

    def change_vehicle_status(
        self, vehicle_id: UUID, to_status: str, *, reason: str, changed_by: UUID
    ) -> None:
        self.calls.append(("status", vehicle_id, to_status, reason, changed_by))

    def update_odometer(self, vehicle_id: UUID, odometer_km: int) -> None:
        self.calls.append(("odometer", vehicle_id, odometer_km))

    def get_user(self, user_id: UUID) -> UserInfo:
        return UserInfo(id=user_id, full_name="Elif Demir")

    def complete_reservation(self, reservation_id: UUID) -> None:
        self.calls.append(("complete", reservation_id))

    def publish_trip_completed(self, event: TripCompletedEvent) -> TripEvaluation:
        self.calls.append(("event",))
        self.events.append(event)
        return self.evaluation


class FakeStore:
    def __init__(self, pickup_odometer_km: int | None = 59450) -> None:
        self.saved: list[HandoverRecordModel] = []
        self.pickup = (
            None
            if pickup_odometer_km is None
            else HandoverRecordModel(
                id=uuid4(),
                reservation_id=RESERVATION_ID,
                type="PICKUP",
                odometer_km=pickup_odometer_km,
                fuel_level_percent=90,
                recorded_by=DRIVER_ID,
                items=[],
            )
        )

    def add(self, record: HandoverRecordModel) -> HandoverRecordModel:
        self.saved.append(record)
        return record

    def has_severe_damage_since(self, vehicle_id: UUID, since: datetime) -> bool:
        return False  # covered with the real repository in test_handover_damage_reports.py

    def find(self, reservation_id: UUID, handover_type: str) -> HandoverRecordModel | None:
        return self.pickup if (reservation_id, handover_type) == (RESERVATION_ID, "PICKUP") else None


@pytest.fixture
def setup(app, client):
    def _setup(modules: FakeModules | None = None, store: FakeStore | None = None):
        modules = modules or FakeModules()
        store = store or FakeStore()
        app.dependency_overrides[router.get_other_modules] = lambda: modules
        app.dependency_overrides[router.get_store] = lambda: store
        return client, modules, store

    yield _setup
    app.dependency_overrides.clear()


def _auth(user_id: UUID = DRIVER_ID, role: Role = Role.STAFF) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user_id, role)}"}


def _body(**changes: object) -> dict[str, object]:
    body: dict[str, object] = {"odometerKm": 60020, "fuelLevelPercent": 35, "items": ITEMS, "damages": []}
    body.update(changes)
    return body


def _problem(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == code
    return response.json()


def _nothing_changed(modules: FakeModules, store: FakeStore) -> None:
    assert store.saved == []
    assert modules.calls == []


# ------------------------------------------------------------------ success (openapi.yaml recordReturn example)


def test_return_with_due_rule_moves_vehicle_to_maintenance(setup):
    client, modules, store = setup(FakeModules(any_rule_due=True))

    response = client.post(URL, json=_body(), headers=_auth())

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["tripKm"] == 570
    assert body["kmLimitExceeded"] is True
    assert body["vehicleStatus"] == "IN_MAINTENANCE"
    assert body["handover"]["type"] == "RETURN"
    assert body["handover"]["odometerKm"] == 60020
    assert body["handover"]["recordedBy"] == {"id": str(DRIVER_ID), "fullName": "Elif Demir"}
    [alert] = body["maintenanceAlerts"]
    assert alert == {
        "id": str(OIL_ALERT.id),
        "vehicleId": str(VEHICLE_ID),
        "plate": "06 FS 102",
        "ruleCode": "OIL_CHANGE",
        "level": "DUE",
        "status": "OPEN",
        "message": OIL_ALERT.message,
        "odometerKmAtAlert": 60020,
        "createdAt": "2026-11-13T15:40:01Z",
    }


def test_steps_run_in_the_documented_order(setup):
    """docs/domain_events.md §4: odometer, complete, event, then the final status once."""
    client, modules, _ = setup(FakeModules(any_rule_due=True))

    client.post(URL, json=_body(), headers=_auth())

    assert modules.calls == [
        ("odometer", VEHICLE_ID, 60020),
        ("complete", RESERVATION_ID),
        ("event",),
        ("status", VEHICLE_ID, "IN_MAINTENANCE", "Return: maintenance due", DRIVER_ID),
    ]


def test_trip_completed_event_carries_the_contract_fields(setup):
    client, modules, _ = setup()

    client.post(URL, json=_body(), headers=_auth())

    [event] = modules.events
    assert (event.reservation_id, event.vehicle_id, event.odometer_km, event.trip_km) == (
        RESERVATION_ID,
        VEHICLE_ID,
        60020,
        570,
    )
    assert event.severe_damage_reported is False
    assert event.occurred_at.tzinfo is not None


def test_return_without_due_rule_makes_vehicle_available(setup):
    client, modules, _ = setup()

    body = client.post(URL, json=_body(odometerKm=59900), headers=_auth()).json()

    assert (body["tripKm"], body["kmLimitExceeded"], body["vehicleStatus"]) == (450, False, "AVAILABLE")
    assert body["maintenanceAlerts"] == []
    assert modules.calls[-1] == ("status", VEHICLE_ID, "AVAILABLE", "Return", DRIVER_ID)


@pytest.mark.parametrize(("odometer", "flagged"), [(59970, False), (59971, True)])
def test_km_limit_boundary_in_the_response(setup, odometer, flagged):
    """US-27 AC3/AC4 on a 400 km estimate: 520 km is within, 521 km is flagged."""
    client, _, _ = setup()
    body = client.post(URL, json=_body(odometerKm=odometer), headers=_auth()).json()
    assert body["kmLimitExceeded"] is flagged


def test_severe_damage_puts_vehicle_out_of_service_and_is_stored(setup):
    client, modules, store = setup(FakeModules(any_rule_due=True))
    damages = [
        {"area": "FRONT", "severity": "SEVERE", "description": "Front bumper cracked"},
        {
            "area": "INTERIOR",
            "severity": "MINOR",
            "description": "Seat stain",
            "photoUrl": "https://example.org/1.jpg",
        },
    ]

    body = client.post(URL, json=_body(damages=damages), headers=_auth()).json()

    assert body["vehicleStatus"] == "OUT_OF_SERVICE"
    assert len(body["maintenanceAlerts"]) == 1  # the due rule still gets its alert
    assert modules.events[0].severe_damage_reported is True
    assert modules.calls[-1] == (
        "status",
        VEHICLE_ID,
        "OUT_OF_SERVICE",
        "Return: severe damage reported",
        DRIVER_ID,
    )
    [record] = store.saved
    assert [(d.area, d.severity, d.vehicle_id, d.reported_by) for d in record.damages] == [
        ("FRONT", "SEVERE", VEHICLE_ID, DRIVER_ID),
        ("INTERIOR", "MINOR", VEHICLE_ID, DRIVER_ID),
    ]
    assert record.damages[1].photo_url == "https://example.org/1.jpg"


def test_fleet_manager_can_return_for_the_driver(setup):
    client, _, _ = setup()
    assert client.post(URL, json=_body(), headers=_auth(uuid4(), Role.FLEET_MANAGER)).status_code == 201


# ------------------------------------------------------------------ errors: nothing changes


def test_no_token_gives_401(setup):
    client, modules, store = setup()
    _problem(client.post(URL, json=_body()), 401, "UNAUTHORIZED")
    _nothing_changed(modules, store)


def test_another_staff_member_gets_403(setup):
    client, modules, store = setup()
    _problem(client.post(URL, json=_body(), headers=_auth(uuid4())), 403, "FORBIDDEN")
    _nothing_changed(modules, store)


def test_unknown_reservation_gives_404(setup):
    client, modules, store = setup()
    _problem(
        client.post(f"/api/v1/reservations/{uuid4()}/return", json=_body(), headers=_auth()), 404, "NOT_FOUND"
    )
    _nothing_changed(modules, store)


@pytest.mark.parametrize("status", ["CONFIRMED", "COMPLETED", "CANCELLED"])
def test_only_an_active_reservation_can_be_returned(setup, status):
    client, modules, store = setup(FakeModules(status=status))
    problem = _problem(client.post(URL, json=_body(), headers=_auth()), 409, "INVALID_RESERVATION_STATE")
    assert status in problem["detail"]
    _nothing_changed(modules, store)


def test_active_reservation_without_pickup_record_gives_409(setup):
    client, modules, store = setup(store=FakeStore(pickup_odometer_km=None))
    _problem(client.post(URL, json=_body(), headers=_auth()), 409, "INVALID_RESERVATION_STATE")
    _nothing_changed(modules, store)


def test_lower_mileage_than_pickup_gives_422(setup):
    client, modules, store = setup()
    problem = _problem(
        client.post(URL, json=_body(odometerKm=59300), headers=_auth()), 422, "ODOMETER_DECREASED"
    )
    assert (
        problem["detail"]
        == "The entered mileage (59,300 km) cannot be lower than the pickup mileage (59,450 km)."
    )
    _nothing_changed(modules, store)


@pytest.mark.parametrize("odometer_km", [9_999_999, 69_451])
def test_implausible_return_mileage_gives_400(setup, odometer_km):
    client, modules, store = setup()
    response = client.post(URL, json=_body(odometerKm=odometer_km), headers=_auth())
    problem = _problem(response, 400, "VALIDATION_ERROR")
    assert problem["errors"][0]["field"] == "odometerKm"
    assert "pickup mileage (59,450 km)" in problem["detail"]
    _nothing_changed(modules, store)


def test_missing_required_item_gives_422(setup):
    client, modules, store = setup()
    _problem(client.post(URL, json=_body(items=ITEMS[:3]), headers=_auth()), 422, "CHECKLIST_INCOMPLETE")
    _nothing_changed(modules, store)


@pytest.mark.parametrize(
    "changes",
    [
        {"fuelLevelPercent": 101},
        {"odometerKm": -1},
        {"items": [*ITEMS, {"code": "TIRES", "ok": False}]},
        {"items": [*ITEMS, {"code": "WIPERS", "ok": True}]},
        {"damages": [{"area": "WHEEL", "severity": "MINOR", "description": "Scratch"}]},
        {"damages": [{"area": "FRONT", "severity": "MINOR", "description": "no"}]},
        {"damages": [{"area": "FRONT", "severity": "CRITICAL", "description": "Scratch"}]},
        {
            "damages": [
                {
                    "area": "ROOF",
                    "severity": "MINOR",
                    "description": "Dent",
                    "photoUrl": "javascript:alert(1)",
                }
            ]
        },
    ],
)
def test_invalid_request_gives_400(setup, changes):
    client, modules, store = setup()
    _problem(client.post(URL, json=_body(**changes), headers=_auth()), 400, "VALIDATION_ERROR")
    _nothing_changed(modules, store)


# ------------------------------------------------------------------ final status table (domain_events.md §3)


@pytest.mark.parametrize(
    ("severe", "due", "expected"),
    [
        (True, True, "OUT_OF_SERVICE"),
        (True, False, "OUT_OF_SERVICE"),
        (False, True, "IN_MAINTENANCE"),
        (False, False, "AVAILABLE"),
    ],
)
def test_final_vehicle_status(severe, due, expected):
    assert final_vehicle_status(severe, due) == expected
    assert return_status_reason(expected).startswith("Return")
