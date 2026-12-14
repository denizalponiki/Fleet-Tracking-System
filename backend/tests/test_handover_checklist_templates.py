"""Tests for T-26.1 (#202): checklist templates and GET /checklist-templates (US-26, US-27)."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.handover.domain import HandoverType, get_template, list_templates
from app.shared.security import Role, issue_token

EXPECTED_CODES = ["TIRES", "LIGHTS", "DOCUMENTS", "CLEANLINESS"]


def _auth_header(role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(uuid4(), role)}"}


def test_domain_has_one_pickup_and_one_return_template():
    types = [t.type for t in list_templates()]
    assert types == [HandoverType.PICKUP, HandoverType.RETURN]


@pytest.mark.parametrize("handover_type", list(HandoverType))
def test_domain_template_items_and_required_codes(handover_type: HandoverType):
    template = get_template(handover_type)
    assert [item.code for item in template.items] == EXPECTED_CODES
    assert template.required_codes() == frozenset(EXPECTED_CODES)
    assert all(item.label for item in template.items)


@pytest.mark.parametrize("role", list(Role))
def test_any_signed_in_role_gets_both_templates(client: TestClient, role: Role):
    res = client.get("/api/v1/checklist-templates", headers=_auth_header(role))

    assert res.status_code == 200
    body = res.json()
    assert [t["type"] for t in body] == ["PICKUP", "RETURN"]
    for template in body:
        assert [item["code"] for item in template["items"]] == EXPECTED_CODES
        for item in template["items"]:
            assert set(item) == {"code", "label", "required"}
            assert item["required"] is True


def test_response_matches_openapi_example_labels(client: TestClient):
    res = client.get("/api/v1/checklist-templates", headers=_auth_header(Role.STAFF))

    first = res.json()[0]["items"][0]
    assert first == {"code": "TIRES", "label": "Tyres and tyre pressure", "required": True}


def test_without_token_returns_401_problem(client: TestClient):
    res = client.get("/api/v1/checklist-templates")

    assert res.status_code == 401
    assert res.headers["content-type"].startswith("application/problem+json")
    assert res.json()["code"] == "UNAUTHORIZED"


def test_invalid_token_returns_401(client: TestClient):
    res = client.get("/api/v1/checklist-templates", headers={"Authorization": "Bearer not-a-jwt"})

    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"
