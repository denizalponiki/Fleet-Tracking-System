"""Final reporting stories: real SQL projections and authenticated HTTP responses."""

import csv
from datetime import UTC, date, datetime, timedelta
from io import StringIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.modules.fuel.models import Expense, FuelReceipt
from app.modules.handover.models import HandoverRecordModel
from app.modules.maintenance.models import MaintenanceAlertModel, MaintenanceRecordModel
from app.modules.reporting.domain import working_time
from app.modules.reservation.models import ReservationModel, RidePassengerModel
from app.modules.vehicle.models import VehicleModel, VehicleStatusChangeModel
from app.shared.db import Base, get_session
from app.shared.security import Role, issue_token

DAY = date(2026, 12, 21)  # Monday
START = datetime(2026, 12, 21, 5, tzinfo=UTC)  # 08:00 Istanbul
HOUR = timedelta(hours=1)
PERIOD = {"from": DAY.isoformat(), "to": DAY.isoformat()}
BASE = "/api/v1/reports/"
NAMES = ("summary", "cost", "carbon", "utilization")


def auth(role=Role.FLEET_MANAGER):
    return {"Authorization": "Bearer " + issue_token(uuid4(), role)}


@pytest.fixture
def db(app):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        app.dependency_overrides[get_session] = lambda: session
        yield session
        app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def fleet(db, client):
    client.headers.update(auth())
    vid, empty, user, trip = [uuid4() for _ in range(4)]
    for key, plate in [(vid, "06 ABC 001"), (empty, "06 ABC 002")]:
        db.add(
            VehicleModel(
                id=key,
                plate=plate,
                vehicle_type="SEDAN",
                seat_count=5,
                fuel_type="DIESEL",
                tank_capacity_liters=60,
                required_license_class="B",
                odometer_km=200,
                status="AVAILABLE",
                created_at=START - 24 * HOUR,
            )
        )
    for at in (START - 8 * HOUR, START + 16 * HOUR):  # local midnight, next midnight
        db.add(
            FuelReceipt(
                vehicle_id=vid,
                liters=10,
                total_price=400,
                odometer_km=100,
                full_tank=True,
                filled_at=at,
                recorded_by=user,
            )
        )
    db.add(Expense(vehicle_id=vid, category="TOLL", amount=50, spent_at=START, recorded_by=user))
    db.add(
        MaintenanceRecordModel(vehicle_id=vid, odometer_km=100, performed_at=DAY, cost=150, recorded_by=user)
    )
    db.add(MaintenanceAlertModel(vehicle_id=vid, rule_id=uuid4(), level="DUE", message="Service due"))
    for status, begin, finish in [("COMPLETED", 0, 5), ("CANCELLED", 5, 9), ("CONFIRMED", -10, 1)]:
        db.add(
            ReservationModel(
                id=trip if status == "COMPLETED" else uuid4(),
                vehicle_id=vid,
                requester_id=user,
                destination_id=uuid4(),
                purpose="Test",
                start_at=START + begin * HOUR,
                end_at=START + finish * HOUR,
                estimated_km=100,
                seats_needed=1,
                status=status,
            )
        )
    db.add(RidePassengerModel(reservation_id=trip, user_id=uuid4(), joined_at=START - HOUR))
    for kind, km, at in [("PICKUP", 100, 0), ("RETURN", 200, 5)]:
        db.add(
            HandoverRecordModel(
                reservation_id=trip,
                type=kind,
                odometer_km=km,
                fuel_level_percent=50,
                recorded_by=user,
                recorded_at=START + at * HOUR,
            )
        )
    for at, old, new in [(2, "AVAILABLE", "IN_MAINTENANCE"), (3, "IN_MAINTENANCE", "AVAILABLE")]:
        db.add(
            VehicleStatusChangeModel(
                vehicle_id=vid, changed_at=START + at * HOUR, from_status=old, to_status=new, reason="Service"
            )
        )
    db.commit()
    return vid, empty


@pytest.mark.parametrize("name", NAMES)
def test_access(client, name):
    assert client.get(BASE + name, params=PERIOD).status_code == 401
    for role in (Role.STAFF, Role.MAINTENANCE_OFFICER):
        assert (
            client.get(BASE + name, params=PERIOD, headers={**auth(role), "Accept": "text/csv"}).status_code
            == 403
        )


@pytest.mark.parametrize(
    "params",
    [{}, {"from": "bad", "to": "2026-01-01"}, {**PERIOD, "to": "2025-01-01"}, {**PERIOD, "vehicleId": "bad"}],
)
def test_validation(client, db, params):
    assert client.get(BASE + "cost", params=params, headers=auth()).status_code == 400


def test_summary(client, fleet):
    response = client.get(BASE + "summary", params=PERIOD, headers={"Accept": "text/csv"})
    data = response.json()
    assert data["totalVehicles"] == data["vehiclesByStatus"]["AVAILABLE"] == 2
    assert data["openMaintenanceAlerts"] == data["sharedRides"] == 1
    assert data["totalCost"] == 600 and data["totalKgCo2"] == 26.8
    assert data["savedKm"] == 100 and data["fleetUtilizationPercent"] == 23.53


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("cost", dict(km=100, fuelCost=400, expenseCost=50, maintenanceCost=150, totalCost=600, costPerKm=6)),
        ("carbon", dict(km=100, liters=10, kgCo2=26.8, gCo2PerKm=268)),
        ("utilization", dict(reservedHours=4, availableHours=8, utilizationPercent=50)),
    ],
)
def test_csv_matches_filtered_json(client, fleet, name, expected):
    params = {**PERIOD, "vehicleId": str(fleet[0])}
    data = client.get(BASE + name, params=params).json()
    (row,) = data["items"]
    assert row.items() >= expected.items()
    if name == "carbon":
        assert data["rideSharingSavedKgCo2"] == 21.44
    response = client.get(BASE + name, params=params, headers={"Accept": "text/csv"})
    assert response.headers["content-type"].startswith("text/csv")
    assert f'filename="fleetsync-{name}-{DAY}_{DAY}.csv"' in response.headers["content-disposition"]
    (exported,) = csv.DictReader(StringIO(response.text))
    assert exported.keys() == row.keys() - {"vehicleId"}
    for key, value in exported.items():
        assert (value if isinstance(row[key], str) else float(value)) == row[key]


def test_empty_vehicle(client, fleet):
    params = {**PERIOD, "vehicleId": str(fleet[1])}
    for name, key, ratio in [("cost", "totalCost", "costPerKm"), ("carbon", "kgCo2", "gCo2PerKm")]:
        (row,) = client.get(BASE + name, params=params).json()["items"]
        assert row[key] == 0 and row[ratio] is None
    assert client.get(BASE + "utilization", params=params).json()["fleetUtilizationPercent"] == 0


def test_work_calendar():
    booking = SimpleNamespace(start_at=START - HOUR, end_at=START + 2 * HOUR)
    assert working_time(START, START + 7 * 24 * HOUR, "AVAILABLE", [], [booking]) == (2, 45)
    assert working_time(START, START + HOUR, "OUT_OF_SERVICE", [], [booking]) == (0, 0)
    assert working_time(
        START, START + HOUR, "AVAILABLE", [(START + 3 * HOUR, "IN_MAINTENANCE", "AVAILABLE")], []
    ) == (0, 0)


def test_tc_rep_04_actual_trip_and_full_tank_average(db, client, fleet):
    vid, _ = fleet
    trip = db.query(ReservationModel).filter_by(status="COMPLETED").one()
    trip.estimated_km = 180
    db.add(RidePassengerModel(reservation_id=trip.id, user_id=uuid4(), joined_at=START - HOUR))
    for record in db.query(HandoverRecordModel):
        record.odometer_km = 10000 if record.type == "PICKUP" else 10200
    db.query(FuelReceipt).delete()
    for at, km, liters, full in [(-30, 10000, 20, True), (2, 10100, 5, False), (5, 10200, 10, True)]:
        db.add(
            FuelReceipt(
                vehicle_id=vid,
                liters=liters,
                total_price=400,
                odometer_km=km,
                full_tank=full,
                filled_at=START + at * HOUR,
                recorded_by=uuid4(),
            )
        )
    db.commit()
    assert client.get(BASE + "carbon", params=PERIOD).json()["rideSharingSavedKgCo2"] == 80.4
    assert client.get(BASE + "summary", params=PERIOD).json()["savedKm"] == 400


def test_tc_rep_05_gasoline_without_consumption(db, client, fleet):
    vid, _ = fleet
    db.get(VehicleModel, vid).fuel_type = "GASOLINE"
    db.query(FuelReceipt).delete()
    db.commit()
    assert client.get(BASE + "carbon", params=PERIOD).json()["rideSharingSavedKgCo2"] == 18.48
