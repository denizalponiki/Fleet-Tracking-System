"""US-14 (#99): list maintenance alerts. Test cases TC-ALR-01 to TC-ALR-06."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance.models import MaintenanceAlertModel, MaintenanceRuleModel
from app.shared.security import Role, issue_token

URL = "/api/v1/maintenance/alerts"
START = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)


def _auth(role: Role = Role.MAINTENANCE_OFFICER) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


@pytest.fixture
def add_alert(session: Session):
    def _add(
        vehicle_id: UUID, hour: int, *, rule: str = "OIL_CHANGE", level: str = "DUE", resolved: bool = False
    ):
        rule_id = session.scalar(select(MaintenanceRuleModel.id).where(MaintenanceRuleModel.code == rule))
        created = START + timedelta(hours=hour)
        alert = MaintenanceAlertModel(
            vehicle_id=vehicle_id,
            rule_id=rule_id,
            level=level,
            status="RESOLVED" if resolved else "OPEN",
            message=f"{rule} alert at hour {hour}",
            odometer_km_at_alert=10000 + hour,
            created_at=created,
            resolved_at=created + timedelta(days=1) if resolved else None,
        )
        session.add(alert)
        session.commit()
        return str(alert.id)

    return _add


@pytest.fixture
def vehicles(add_vehicle):
    plans = {"OIL_CHANGE": (0, date(2026, 1, 1))}
    return [add_vehicle(10000, plate=f"06 FS 10{n}", **plans) for n in (1, 2, 3)]


def test_open_filter_returns_open_alerts_newest_first(api: TestClient, vehicles, add_alert):
    """TC-ALR-01 (AC1)."""
    older = add_alert(vehicles[0], 1)
    add_alert(vehicles[1], 2, resolved=True)
    newer = add_alert(vehicles[2], 3, rule="INSPECTION", level="DUE_SOON")

    res = api.get(URL, params={"status": "OPEN"}, headers=_auth())

    assert res.status_code == 200
    body = res.json()
    assert [a["id"] for a in body["content"]] == [newer, older]
    assert body["page"] == {"page": 0, "size": 20, "totalElements": 2, "totalPages": 1}


def test_vehicle_filter_returns_only_that_vehicle(api: TestClient, vehicles, add_alert):
    """TC-ALR-02 (AC2)."""
    add_alert(vehicles[0], 1)
    mine = add_alert(vehicles[1], 2)
    add_alert(vehicles[2], 3)

    res = api.get(URL, params={"vehicleId": str(vehicles[1])}, headers=_auth())

    assert [a["id"] for a in res.json()["content"]] == [mine]


def test_without_filters_every_alert_is_listed_with_its_fields(api: TestClient, vehicles, add_alert):
    """TC-ALR-03."""
    open_id = add_alert(vehicles[0], 1)
    resolved_id = add_alert(vehicles[1], 2, resolved=True)

    content = api.get(URL, headers=_auth()).json()["content"]

    assert [a["id"] for a in content] == [resolved_id, open_id]
    assert content[0] == {
        "id": resolved_id,
        "vehicleId": str(vehicles[1]),
        "plate": "06 FS 102",
        "ruleCode": "OIL_CHANGE",
        "level": "DUE",
        "status": "RESOLVED",
        "message": "OIL_CHANGE alert at hour 2",
        "odometerKmAtAlert": 10002,
        "createdAt": content[0]["createdAt"],
        "resolvedAt": content[0]["resolvedAt"],
    }
    assert datetime.fromisoformat(content[0]["resolvedAt"]) > datetime.fromisoformat(content[0]["createdAt"])
    assert content[1]["resolvedAt"] is None


def test_level_and_status_filters_combine(api: TestClient, vehicles, add_alert):
    """TC-ALR-04."""
    due = add_alert(vehicles[0], 1)
    add_alert(vehicles[1], 2, level="DUE_SOON")
    add_alert(vehicles[2], 3, resolved=True)

    res = api.get(URL, params={"status": "OPEN", "level": "DUE"}, headers=_auth())

    assert [a["id"] for a in res.json()["content"]] == [due]


def test_vehicle_without_alerts_gives_an_empty_page(api: TestClient, vehicles, add_alert):
    """TC-ALR-05."""
    add_alert(vehicles[0], 1)

    res = api.get(URL, params={"vehicleId": str(vehicles[2])}, headers=_auth())

    assert res.status_code == 200
    assert res.json() == {"content": [], "page": {"page": 0, "size": 20, "totalElements": 0, "totalPages": 0}}


@pytest.mark.parametrize(
    "params",
    [{"status": "CLOSED"}, {"level": "LOW"}, {"vehicleId": "x"}, {"size": 0}, {"size": 101}, {"page": -1}],
)
def test_invalid_filters_are_400(api: TestClient, params):
    """TC-ALR-06."""
    res = api.get(URL, params=params, headers=_auth())

    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_badge_query_counts_every_open_alert(api: TestClient, vehicles, add_alert):
    """ADR-006: the web app polls status=OPEN&size=1 and shows totalElements as the badge."""
    for hour in range(3):
        add_alert(vehicles[hour], hour)

    body = api.get(URL, params={"status": "OPEN", "size": 1}, headers=_auth()).json()

    assert len(body["content"]) == 1
    assert body["page"] == {"page": 0, "size": 1, "totalElements": 3, "totalPages": 3}


def test_second_page(api: TestClient, vehicles, add_alert):
    ids = [add_alert(vehicles[hour], hour) for hour in range(3)]

    body = api.get(URL, params={"page": 1, "size": 2}, headers=_auth()).json()

    assert [a["id"] for a in body["content"]] == [ids[0]]


@pytest.mark.parametrize("role", list(Role))
def test_every_signed_in_role_can_list(api: TestClient, role: Role):
    assert api.get(URL, headers=_auth(role)).status_code == 200


def test_without_token_returns_401(api: TestClient):
    assert api.get(URL).status_code == 401
