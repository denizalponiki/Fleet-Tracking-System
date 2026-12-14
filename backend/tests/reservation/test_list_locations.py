"""US-18 · List trip destinations. One test covers each acceptance criterion.

AC1 · Given predefined destinations, when the list is requested, then each destination
is returned with its distance from the main campus.
TC-LOC-01 (no missing or duplicate destination) and TC-LOC-02 (positive integer km)
are both checked here. TC-LOC-03 is the end-to-end screen test.
"""

from uuid import uuid4

import pytest

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination
from app.shared.security import Role, issue_token

# Frozen contract example from docs/openapi.yaml (schema Location).
KONYA_CAMPUS = {
    "id": "9c2b0000-0000-4000-8000-00000000c042",
    "name": "Konya Campus",
    "city": "Konya",
    "distanceKmFromBase": 200,
}


def _auth(role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


@pytest.mark.parametrize("role", [Role.STAFF, Role.FLEET_MANAGER, Role.MAINTENANCE_OFFICER])
def test_each_predefined_destination_is_returned_with_its_distance(client, role):
    response = client.get("/api/v1/locations", headers=_auth(role))

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    by_id = {item["id"]: item for item in body}
    assert len(by_id) == len(body) == len(PREDEFINED_DESTINATIONS)
    assert by_id[KONYA_CAMPUS["id"]] == KONYA_CAMPUS

    for destination in PREDEFINED_DESTINATIONS:
        item = by_id[str(destination.id)]
        assert item["name"] == destination.name
        assert item["city"] == destination.city
        assert item["distanceKmFromBase"] == destination.distance_km_from_base
        assert type(item["distanceKmFromBase"]) is int
        assert item["distanceKmFromBase"] > 0


def test_list_locations_without_a_token_is_unauthorized(client):
    response = client.get("/api/v1/locations")

    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "UNAUTHORIZED"


def test_distance_from_the_main_campus_must_be_a_positive_integer():
    with pytest.raises(ValueError, match="positive integer"):
        Destination(uuid4(), "Nowhere Campus", "Nowhere", 0)
    with pytest.raises(ValueError, match="positive integer"):
        Destination(uuid4(), "Nowhere Campus", "Nowhere", -10)
