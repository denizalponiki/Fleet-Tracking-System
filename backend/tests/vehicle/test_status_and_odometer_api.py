"""vehicle/api.py functions used by handover: change_vehicle_status (docs/uml/state_diagrams.md §1)
and update_odometer (SD-5, SD-6)."""

from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.models import VehicleModel, VehicleStatusChangeModel
from app.shared.problems import DomainError


@pytest.fixture
def vehicle(session: Session) -> VehicleModel:
    model = VehicleModel(
        id=uuid4(),
        plate="06 FS 102",
        vehicle_type="MINIBUS",
        seat_count=9,
        fuel_type="DIESEL",
        tank_capacity_liters=90,
        required_license_class="D1",
        odometer_km=59450,
        status="AVAILABLE",
    )
    session.add(model)
    session.flush()
    return model


ALLOWED = [
    ("AVAILABLE", "IN_USE"),
    ("IN_USE", "AVAILABLE"),
    ("IN_USE", "IN_MAINTENANCE"),
    ("IN_USE", "OUT_OF_SERVICE"),
    ("AVAILABLE", "IN_MAINTENANCE"),
    ("AVAILABLE", "OUT_OF_SERVICE"),
    ("OUT_OF_SERVICE", "IN_MAINTENANCE"),
    ("IN_MAINTENANCE", "AVAILABLE"),
]
STATUSES = ["AVAILABLE", "IN_USE", "IN_MAINTENANCE", "OUT_OF_SERVICE"]
REJECTED = [(a, b) for a in STATUSES for b in STATUSES if (a, b) not in ALLOWED]


@pytest.mark.parametrize(("from_status", "to_status"), ALLOWED)
def test_allowed_transition_changes_the_status(session, vehicle, from_status, to_status):
    vehicle.status = from_status
    vehicle_api.change_vehicle_status(session, vehicle.id, to_status, reason="Test transition")

    assert vehicle_api.get_vehicle(session, vehicle.id).status == to_status


@pytest.mark.parametrize(("from_status", "to_status"), REJECTED)
def test_other_transitions_are_rejected_with_409(session, vehicle, from_status, to_status):
    vehicle.status = from_status
    with pytest.raises(DomainError) as error:
        vehicle_api.change_vehicle_status(session, vehicle.id, to_status, reason="Test transition")

    assert (error.value.status, error.value.code) == (409, "INVALID_STATUS_TRANSITION")
    assert vehicle_api.get_vehicle(session, vehicle.id).status == from_status


def test_each_change_is_recorded_with_reason_and_user(session, vehicle):
    user_id = uuid4()
    vehicle_api.change_vehicle_status(session, vehicle.id, "IN_USE", reason="Pickup", changed_by=user_id)
    vehicle_api.change_vehicle_status(session, vehicle.id, "AVAILABLE", reason="Return")

    rows = session.scalars(
        select(VehicleStatusChangeModel).order_by(VehicleStatusChangeModel.changed_at)
    ).all()
    assert [(r.from_status, r.to_status, r.reason, r.changed_by) for r in rows] == [
        ("AVAILABLE", "IN_USE", "Pickup", user_id),
        ("IN_USE", "AVAILABLE", "Return", None),
    ]


def test_rejected_change_is_not_recorded(session, vehicle):
    with pytest.raises(DomainError):
        vehicle_api.change_vehicle_status(session, vehicle.id, "AVAILABLE", reason="Same status")

    assert session.scalars(select(VehicleStatusChangeModel)).all() == []


def test_unknown_status_is_rejected_with_400(session, vehicle):
    with pytest.raises(DomainError) as error:
        vehicle_api.change_vehicle_status(session, vehicle.id, "PARKED", reason="Test transition")

    assert (error.value.status, error.value.code) == (400, "VALIDATION_ERROR")


def test_status_change_of_unknown_vehicle_is_404(session):
    with pytest.raises(DomainError) as error:
        vehicle_api.change_vehicle_status(session, uuid4(), "IN_USE", reason="Pickup")

    assert (error.value.status, error.value.code) == (404, "NOT_FOUND")


def test_update_odometer_raises_the_mileage(session, vehicle):
    vehicle_api.update_odometer(session, vehicle.id, 60020)

    assert vehicle_api.get_vehicle(session, vehicle.id).odometer_km == 60020


def test_update_odometer_accepts_the_same_mileage(session, vehicle):
    vehicle_api.update_odometer(session, vehicle.id, 59450)

    assert vehicle_api.get_vehicle(session, vehicle.id).odometer_km == 59450


def test_lower_mileage_is_rejected_with_422(session, vehicle):
    with pytest.raises(DomainError) as error:
        vehicle_api.update_odometer(session, vehicle.id, 59449)

    assert (error.value.status, error.value.code) == (422, "ODOMETER_DECREASED")
    assert vehicle_api.get_vehicle(session, vehicle.id).odometer_km == 59450


def test_odometer_of_unknown_vehicle_is_404(session):
    with pytest.raises(DomainError) as error:
        vehicle_api.update_odometer(session, uuid4(), 1000)

    assert (error.value.status, error.value.code) == (404, "NOT_FOUND")
