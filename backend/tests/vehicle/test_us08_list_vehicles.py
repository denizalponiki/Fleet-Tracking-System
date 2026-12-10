"""US-08 (#93): list vehicles and return vehicle details. Test cases TC-VEH-09 to TC-VEH-15."""

from datetime import datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.main import MODULE_ROUTERS
from app.modules.maintenance.models import MaintenancePlanModel, MaintenanceRuleModel
from app.modules.reservation.router import router as reservation_router
from app.modules.vehicle import api as vehicle_api
from app.modules.vehicle.models import VehicleModel
from app.modules.vehicle.router import router as vehicle_router
from app.shared.security import Role, issue_token

URL = "/api/v1/vehicles"


def _auth(role: Role = Role.STAFF) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


def _add(api: TestClient, plate: str, **overrides: object) -> str:
    body = {
        "plate": plate,
        "type": "MINIBUS",
        "seatCount": 9,
        "fuelType": "DIESEL",
        "tankCapacityLiters": 90,
        "requiredLicenseClass": "B",
        "odometerKm": 1000,
    }
    res = api.post(URL, json=body | overrides, headers=_auth(Role.FLEET_MANAGER))
    assert res.status_code == 201
    return res.json()["id"]


@pytest.fixture
def fleet(api: TestClient, session: Session) -> dict[str, str]:
    """Plate → id. Added in an order that is not the plate order."""
    ids = {
        "06 FS 103": _add(api, "06 FS 103", type="SEDAN", seatCount=5),
        "06 FS 101": _add(api, "06 FS 101"),
        "06 FS 102": _add(api, "06 FS 102", seatCount=17),
        "06 FS 104": _add(api, "06 FS 104", type="SEDAN", seatCount=9),
    }
    session.get(VehicleModel, UUID(ids["06 FS 102"])).status = "IN_USE"
    session.get(VehicleModel, UUID(ids["06 FS 104"])).status = "IN_MAINTENANCE"
    session.commit()
    return ids


def _list(api: TestClient, **params: object) -> dict:
    res = api.get(URL, params=params, headers=_auth())
    assert res.status_code == 200
    return res.json()


def _plates(page: dict) -> list[str]:
    return [v["plate"] for v in page["content"]]


def test_list_is_filtered_by_status(api: TestClient, fleet: dict[str, str]):
    """TC-VEH-09"""
    page = _list(api, status="AVAILABLE")
    assert _plates(page) == ["06 FS 101", "06 FS 103"]
    assert page["page"]["totalElements"] == 2


def test_list_without_filters_returns_every_vehicle_by_plate(api: TestClient, fleet: dict[str, str]):
    """TC-VEH-10"""
    page = _list(api)
    assert _plates(page) == ["06 FS 101", "06 FS 102", "06 FS 103", "06 FS 104"]
    assert page["page"] == {"page": 0, "size": 20, "totalElements": 4, "totalPages": 1}
    for vehicle in page["content"]:
        assert vehicle["status"]
        assert {"overallStatus", "nextRuleCode", "remainingKm", "remainingDays"} == set(
            vehicle["maintenance"]
        )


def test_filters_are_combined(api: TestClient, fleet: dict[str, str]):
    """TC-VEH-11"""
    assert _plates(_list(api, type="MINIBUS", minSeats=10)) == ["06 FS 102"]
    assert _plates(_list(api, type="MINIBUS", minSeats=9)) == ["06 FS 101", "06 FS 102"]


def test_list_is_split_into_pages(api: TestClient, fleet: dict[str, str]):
    page = _list(api, page=1, size=3)
    assert _plates(page) == ["06 FS 104"]
    assert page["page"] == {"page": 1, "size": 3, "totalElements": 4, "totalPages": 2}


def test_empty_fleet(api: TestClient):
    assert _list(api) == {
        "content": [],
        "page": {"page": 0, "size": 20, "totalElements": 0, "totalPages": 0},
    }


@pytest.mark.parametrize(
    "params", [{"status": "BROKEN"}, {"type": "BUS"}, {"minSeats": 0}, {"page": -1}, {"size": 101}]
)
def test_invalid_filter_is_rejected(api: TestClient, params: dict[str, object]):
    """TC-VEH-12"""
    res = api.get(URL, params=params, headers=_auth())
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_details_of_a_vehicle(api: TestClient, fleet: dict[str, str]):
    res = api.get(f"{URL}/{fleet['06 FS 102']}", headers=_auth())
    assert res.status_code == 200
    assert res.json() == _list(api, status="IN_USE")["content"][0]
    assert res.json()["plate"] == "06 FS 102"


def test_details_of_an_unknown_vehicle(api: TestClient):
    """TC-VEH-13"""
    res = api.get(f"{URL}/{uuid4()}", headers=_auth())
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_vehicle_id_that_is_not_a_uuid(api: TestClient):
    """TC-VEH-14"""
    res = api.get(f"{URL}/102", headers=_auth())
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_read_vehicles(api: TestClient, fleet: dict[str, str], role: Role):
    """TC-VEH-15"""
    assert api.get(URL, headers=_auth(role)).status_code == 200
    assert api.get(f"{URL}/{fleet['06 FS 101']}", headers=_auth(role)).status_code == 200


def test_without_token_returns_401(api: TestClient):
    assert api.get(URL).status_code == 401
    assert api.get(f"{URL}/{uuid4()}").status_code == 401


# ------------------------------------------------------------ maintenance summary


def test_summary_is_calculated_from_the_current_odometer(
    api: TestClient, session: Session, fleet: dict[str, str]
):
    """Demo vehicle 06 FS 102: last oil change at 50,000 km, now at 59,450 km."""
    vehicle_id = UUID(fleet["06 FS 102"])
    oil_id = session.scalar(select(MaintenanceRuleModel.id).where(MaintenanceRuleModel.code == "OIL_CHANGE"))
    session.get(MaintenancePlanModel, (vehicle_id, oil_id)).last_service_km = 50000
    session.get(VehicleModel, vehicle_id).odometer_km = 59450
    session.commit()

    summaries = {v["plate"]: v["maintenance"] for v in _list(api)["content"]}
    assert summaries["06 FS 102"]["overallStatus"] == "DUE_SOON"
    assert summaries["06 FS 102"]["nextRuleCode"] == "OIL_CHANGE"
    assert summaries["06 FS 102"]["remainingKm"] == 550
    assert summaries["06 FS 101"]["overallStatus"] == "OK"


def test_summary_is_calculated_from_todays_date(api: TestClient, session: Session, fleet: dict[str, str]):
    vehicle_id = UUID(fleet["06 FS 101"])
    inspection_id = session.scalar(
        select(MaintenanceRuleModel.id).where(MaintenanceRuleModel.code == "INSPECTION")
    )
    today = datetime.now(ZoneInfo("Europe/Istanbul")).date()
    session.get(MaintenancePlanModel, (vehicle_id, inspection_id)).last_service_date = today - timedelta(
        days=800
    )
    session.commit()

    maintenance = api.get(f"{URL}/{vehicle_id}", headers=_auth()).json()["maintenance"]
    assert (maintenance["overallStatus"], maintenance["nextRuleCode"]) == ("DUE", "INSPECTION")
    assert maintenance["remainingDays"] < 0


def test_switched_off_rule_is_not_in_the_summary(api: TestClient, session: Session, fleet: dict[str, str]):
    for rule in session.scalars(select(MaintenanceRuleModel)):
        rule.active = rule.code == "INSPECTION"
    session.commit()
    assert {v["maintenance"]["nextRuleCode"] for v in _list(api)["content"]} == {"INSPECTION"}


def test_vehicle_without_plans_is_ok(api: TestClient, session: Session, fleet: dict[str, str]):
    for plan in session.scalars(select(MaintenancePlanModel)):
        session.delete(plan)
    session.commit()
    assert [v["maintenance"] for v in _list(api)["content"]] == [{"overallStatus": "OK"}] * 4


def test_number_of_queries_does_not_grow_with_the_fleet(
    api: TestClient, session: Session, fleet: dict[str, str]
):
    statements: list[str] = []
    event.listen(session.get_bind(), "before_cursor_execute", lambda *args: statements.append(args[2]))

    _list(api, size=1)
    for_one = len(statements)
    statements.clear()
    assert len(_list(api)["content"]) == 4
    assert len(statements) == for_one


# ------------------------------------------------------------ other modules


def test_facade_lists_the_whole_fleet(session: Session, fleet: dict[str, str]):
    vehicles = vehicle_api.list_vehicles(session)
    assert [v.plate for v in vehicles] == sorted(fleet)
    assert vehicles[1] == vehicle_api.get_vehicle(session, UUID(fleet["06 FS 102"]))


def test_recommendations_path_is_matched_before_the_vehicle_id():
    """GET /vehicles/recommendations belongs to reservation (US-19) and must not be read as a vehicle id."""
    assert MODULE_ROUTERS.index(reservation_router) < MODULE_ROUTERS.index(vehicle_router)
