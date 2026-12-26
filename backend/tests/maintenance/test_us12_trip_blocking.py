"""US-12 (#97): block a vehicle whose maintenance is too close for a trip. Test cases TC-REC-01 to TC-REC-03."""

from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance.api import MaintenanceFinding, TripMaintenance, assess_for_trip
from app.modules.maintenance.domain import add_months
from app.modules.maintenance.models import MaintenanceRuleModel
from app.shared.problems import DomainError
from tests.maintenance.conftest import NOW, TODAY

ISTANBUL = ZoneInfo("Europe/Istanbul")
TOMORROW = NOW + timedelta(days=1)


def test_350_km_left_is_not_enough_for_a_300_km_trip(session: Session, add_vehicle):
    """TC-REC-01, AC1: 350 < 300 + 100"""
    vehicle_id = add_vehicle(9650, OIL_CHANGE=(0, TODAY))
    assert assess_for_trip(session, vehicle_id, 300, TOMORROW) == TripMaintenance(
        blocks=(
            MaintenanceFinding(
                "MAINTENANCE_DUE",
                "Periodic oil service due in 350 km; the trip needs 300 km plus a 100 km safety buffer.",
            ),
        )
    )


def test_400_km_left_is_enough_for_a_300_km_trip(session: Session, add_vehicle):
    """TC-REC-02, AC2: 400 is not below 400. The vehicle is offered with a warning."""
    vehicle_id = add_vehicle(9600, OIL_CHANGE=(0, TODAY))
    assert assess_for_trip(session, vehicle_id, 300, TOMORROW) == TripMaintenance(
        warnings=(MaintenanceFinding("MAINTENANCE_DUE_SOON", "Periodic oil service due in 400 km."),)
    )


def test_demo_vehicles(session: Session, add_vehicle):
    """400 km demo trip: 06 FS 101 has 100 km left and is blocked, 06 FS 102 has 550 km left and is offered."""
    blocked = add_vehicle(39900, plate="06 FS 101", OIL_CHANGE=(30000, TODAY))
    offered = add_vehicle(59450, plate="06 FS 102", OIL_CHANGE=(50000, TODAY))
    assert [f.code for f in assess_for_trip(session, blocked, 400, TOMORROW).blocks] == ["MAINTENANCE_DUE"]
    assert assess_for_trip(session, offered, 400, TOMORROW).blocks == ()


def test_nothing_is_reported_when_the_service_is_far_away(session: Session, add_vehicle):
    vehicle_id = add_vehicle(0, OIL_CHANGE=(0, TODAY), INSPECTION=(0, TODAY))
    assert assess_for_trip(session, vehicle_id, 300, TOMORROW) == TripMaintenance()


def test_due_date_before_the_trip_ends_blocks_the_vehicle(session: Session, add_vehicle):
    """TC-REC-03, AC3"""
    serviced = TODAY - timedelta(days=600)
    due = add_months(serviced, 24)
    vehicle_id = add_vehicle(0, INSPECTION=(0, serviced))
    trip_end = datetime(due.year, due.month, due.day, 18, tzinfo=ISTANBUL) + timedelta(days=3)

    assert assess_for_trip(session, vehicle_id, 300, trip_end) == TripMaintenance(
        blocks=(
            MaintenanceFinding(
                "MAINTENANCE_DUE",
                f"Periodic vehicle inspection is due on {due.isoformat()}, before the trip ends.",
            ),
        )
    )


@pytest.mark.parametrize(("minutes", "blocked"), [(-1, False), (0, False), (1, True)])
def test_due_day_starts_at_midnight_in_istanbul(session: Session, add_vehicle, minutes: int, blocked: bool):
    serviced = TODAY - timedelta(days=600)
    due = add_months(serviced, 24)
    vehicle_id = add_vehicle(0, INSPECTION=(0, serviced))
    midnight = datetime(due.year, due.month, due.day, tzinfo=ISTANBUL)
    trip_end = (midnight + timedelta(minutes=minutes)).astimezone(ZoneInfo("UTC"))
    assert bool(assess_for_trip(session, vehicle_id, 300, trip_end).blocks) is blocked


def test_service_that_is_due_soon_by_date_is_a_warning(session: Session, add_vehicle):
    serviced = TODAY - timedelta(days=715)
    days = (add_months(serviced, 24) - TODAY).days
    vehicle_id = add_vehicle(0, INSPECTION=(0, serviced))
    assert 2 < days <= 30
    assert assess_for_trip(session, vehicle_id, 300, TOMORROW) == TripMaintenance(
        warnings=(
            MaintenanceFinding("MAINTENANCE_DUE_SOON", f"Periodic vehicle inspection due in {days} days."),
        )
    )


@pytest.mark.parametrize(
    ("odometer", "message"),
    [
        (10000, "Periodic oil service is due now."),
        (10050, "Periodic oil service is overdue by 50 km."),
    ],
)
def test_message_of_a_due_service(session: Session, add_vehicle, odometer: int, message: str):
    vehicle_id = add_vehicle(odometer, OIL_CHANGE=(0, TODAY))
    assert [f.message for f in assess_for_trip(session, vehicle_id, 1, TOMORROW).blocks] == [message]


def test_every_blocking_rule_is_reported_and_the_most_critical_is_first(session: Session, add_vehicle):
    vehicle_id = add_vehicle(39700, OIL_CHANGE=(30000, TODAY), TIRE_LIFE=(0, TODAY), INSPECTION=(0, TODAY))
    result = assess_for_trip(session, vehicle_id, 300, TOMORROW)
    assert [f.message.split(" due")[0] for f in result.blocks] == ["Tyre life", "Periodic oil service"]
    assert result.warnings == ()


def test_switched_off_rule_does_not_block(session: Session, add_vehicle):
    vehicle_id = add_vehicle(10050, OIL_CHANGE=(0, TODAY))
    session.scalar(
        select(MaintenanceRuleModel).where(MaintenanceRuleModel.code == "OIL_CHANGE")
    ).active = False
    session.commit()
    assert assess_for_trip(session, vehicle_id, 300, TOMORROW) == TripMaintenance()


def test_unknown_vehicle(session: Session):
    with pytest.raises(DomainError) as exc:
        assess_for_trip(session, uuid4(), 300, TOMORROW)
    assert (exc.value.status, exc.value.code) == (404, "NOT_FOUND")
