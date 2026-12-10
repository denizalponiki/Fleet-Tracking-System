"""US-13 (#98): evaluate the maintenance rules when a vehicle is returned. TC-MNT-05 to TC-MNT-07."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance import api as maintenance_api
from app.modules.maintenance.domain import add_months
from app.modules.maintenance.models import MaintenanceAlertModel
from app.modules.vehicle import api as vehicle_api
from app.shared.events import DomainEvent, EventBus
from app.shared.problems import DomainError
from app.shared.security import Role, issue_token

NOW = datetime.now(UTC)
TODAY = NOW.astimezone(ZoneInfo("Europe/Istanbul")).date()


def _open_alerts(session: Session) -> list[MaintenanceAlertModel]:
    return list(session.scalars(select(MaintenanceAlertModel).where(MaintenanceAlertModel.status == "OPEN")))


def test_9999_km_raises_no_due_alert(session, add_vehicle):
    """TC-MNT-05 (AC1): the oil change is only due soon, so the vehicle can become AVAILABLE."""
    vehicle_id = add_vehicle(9999, OIL_CHANGE=(0, TODAY))

    result = maintenance_api.evaluate_trip(session, vehicle_id, 9999, NOW)

    assert result.vehicle_id == vehicle_id
    assert result.any_rule_due is False
    assert [(a.rule_code, a.level) for a in result.alerts] == [("OIL_CHANGE", "DUE_SOON")]


@pytest.mark.parametrize("odometer_km", [10000, 10050])
def test_reaching_the_interval_raises_a_due_alert(session, add_vehicle, odometer_km):
    """TC-MNT-06 and TC-MNT-07 (AC2, AC3)."""
    vehicle_id = add_vehicle(odometer_km, OIL_CHANGE=(0, TODAY))

    result = maintenance_api.evaluate_trip(session, vehicle_id, odometer_km, NOW)

    assert result.any_rule_due is True
    [alert] = result.alerts
    assert (alert.vehicle_id, alert.plate, alert.rule_code) == (vehicle_id, "06 FS 101", "OIL_CHANGE")
    assert (alert.level, alert.status, alert.odometer_km_at_alert) == ("DUE", "OPEN", odometer_km)
    assert "10,000 km service is due" in alert.message
    assert alert.resolved_at is None
    assert [a.id for a in _open_alerts(session)] == [alert.id]


def test_due_soon_alert_is_raised_to_due_instead_of_opening_a_second_one(session, add_vehicle):
    vehicle_id = add_vehicle(9500, OIL_CHANGE=(0, TODAY))
    [due_soon] = maintenance_api.evaluate_trip(session, vehicle_id, 9500, NOW).alerts

    [due] = maintenance_api.evaluate_trip(session, vehicle_id, 10020, NOW).alerts

    assert due.id == due_soon.id
    assert (due.level, due.odometer_km_at_alert) == ("DUE", 10020)
    assert len(_open_alerts(session)) == 1


def test_an_alert_that_is_already_open_is_not_reported_again(session, add_vehicle):
    vehicle_id = add_vehicle(10000, OIL_CHANGE=(0, TODAY))
    maintenance_api.evaluate_trip(session, vehicle_id, 10000, NOW)

    result = maintenance_api.evaluate_trip(session, vehicle_id, 10100, NOW)

    assert result.any_rule_due is True
    assert result.alerts == ()
    assert len(_open_alerts(session)) == 1


def test_rule_due_by_date_raises_an_alert(session, add_vehicle):
    last = add_months(TODAY, -25)
    vehicle_id = add_vehicle(20000, INSPECTION=(20000, last))

    [alert] = maintenance_api.evaluate_trip(session, vehicle_id, 20000, NOW).alerts

    assert (alert.rule_code, alert.level) == ("INSPECTION", "DUE")
    assert add_months(last, 24).isoformat() in alert.message


def test_rules_that_are_ok_raise_nothing(session, add_vehicle):
    vehicle_id = add_vehicle(1000, OIL_CHANGE=(0, TODAY), INSPECTION=(0, TODAY))

    result = maintenance_api.evaluate_trip(session, vehicle_id, 1000, NOW)

    assert (result.any_rule_due, result.alerts) == (False, ())
    assert _open_alerts(session) == []


def test_several_rules_most_critical_first(session, add_vehicle):
    vehicle_id = add_vehicle(
        40000, OIL_CHANGE=(30000, TODAY), TIRE_LIFE=(1000, TODAY), INSPECTION=(0, TODAY - timedelta(days=710))
    )

    result = maintenance_api.evaluate_trip(session, vehicle_id, 40000, NOW)

    assert [(a.rule_code, a.level) for a in result.alerts] == [
        ("OIL_CHANGE", "DUE"),
        ("TIRE_LIFE", "DUE_SOON"),
        ("INSPECTION", "DUE_SOON"),
    ]


def test_evaluation_does_not_change_the_vehicle_status(session, add_vehicle):
    """docs/domain_events.md §3: handover sets the final status once."""
    vehicle_id = add_vehicle(10000, OIL_CHANGE=(0, TODAY))

    maintenance_api.evaluate_trip(session, vehicle_id, 10000, NOW)

    assert vehicle_api.get_vehicle(session, vehicle_id).status == "AVAILABLE"


def test_unknown_vehicle_is_404(session):
    with pytest.raises(DomainError) as error:
        maintenance_api.evaluate_trip(session, uuid4(), 1000, NOW)

    assert (error.value.status, error.value.code) == (404, "NOT_FOUND")


def test_alert_raised_on_return_is_in_the_open_list(api: TestClient, session, add_vehicle):
    """AC4."""
    vehicle_id = add_vehicle(10000, OIL_CHANGE=(0, TODAY))
    [alert] = maintenance_api.evaluate_trip(session, vehicle_id, 10000, NOW).alerts
    session.commit()

    token = issue_token(uuid4(), Role.MAINTENANCE_OFFICER)
    res = api.get("/api/v1/maintenance/alerts?status=OPEN", headers={"Authorization": f"Bearer {token}"})

    assert res.status_code == 200
    assert [a["id"] for a in res.json()["content"]] == [str(alert.id)]


@dataclass(frozen=True, kw_only=True)
class _TripCompleted(DomainEvent):
    """Same fields as handover's TripCompletedEvent (docs/domain_events.md §2)."""

    reservation_id: UUID
    vehicle_id: UUID
    odometer_km: int
    trip_km: int
    severe_damage_reported: bool


def test_handler_evaluates_the_trip_from_the_event(session, add_vehicle):
    """app.main subscribes on_trip_completed; handover gets the result back from bus.publish."""
    vehicle_id = add_vehicle(60020, OIL_CHANGE=(50000, TODAY))
    bus = EventBus()
    bus.subscribe(_TripCompleted, maintenance_api.on_trip_completed)
    event = _TripCompleted(
        reservation_id=uuid4(),
        vehicle_id=vehicle_id,
        odometer_km=60020,
        trip_km=570,
        severe_damage_reported=False,
    )

    [result] = bus.publish(event, session)

    assert isinstance(result, maintenance_api.TripEvaluationResult)
    assert result.any_rule_due is True
    assert [(a.rule_code, a.level, a.odometer_km_at_alert) for a in result.alerts] == [
        ("OIL_CHANGE", "DUE", 60020)
    ]
