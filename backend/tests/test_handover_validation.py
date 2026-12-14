"""T-26.3 (#204) and T-27.2 (#206): handover validation rules, trip distance and the km-limit flag."""

import pytest
from pydantic import ValidationError

from app.modules.handover.domain import (
    ChecklistItemResult,
    HandoverType,
    ensure_checklist_complete,
    ensure_odometer_not_decreased,
    is_km_limit_exceeded,
    trip_km,
)
from app.modules.handover.schemas import PickupRequest
from app.shared.problems import DomainError

ALL_CODES = ("TIRES", "LIGHTS", "DOCUMENTS", "CLEANLINESS")


def _items(*codes: str, ok: bool = True) -> list[ChecklistItemResult]:
    return [ChecklistItemResult(code=code, ok=ok) for code in codes]


# ------------------------------------------------------------ checklist (US-26 AC2)


@pytest.mark.parametrize("handover_type", list(HandoverType))
def test_complete_checklist_passes(handover_type: HandoverType) -> None:
    ensure_checklist_complete(handover_type, _items(*ALL_CODES))


def test_item_marked_not_ok_with_note_still_counts_as_checked() -> None:
    items = [
        *_items("TIRES", "LIGHTS", "DOCUMENTS"),
        ChecklistItemResult("CLEANLINESS", ok=False, note="Stain"),
    ]
    ensure_checklist_complete(HandoverType.PICKUP, items)


@pytest.mark.parametrize("handover_type", list(HandoverType))
def test_missing_required_items_give_checklist_incomplete(handover_type: HandoverType) -> None:
    with pytest.raises(DomainError) as exc:
        ensure_checklist_complete(handover_type, _items("DOCUMENTS", "CLEANLINESS"))
    assert exc.value.status == 422
    assert exc.value.code == "CHECKLIST_INCOMPLETE"
    assert exc.value.detail == "Required items not checked: TIRES, LIGHTS."


def test_empty_checklist_lists_every_required_item_in_template_order() -> None:
    with pytest.raises(DomainError) as exc:
        ensure_checklist_complete(HandoverType.PICKUP, [])
    assert exc.value.detail == "Required items not checked: TIRES, LIGHTS, DOCUMENTS, CLEANLINESS."


# ------------------------------------------------------------- odometer (US-26 AC3)


@pytest.mark.parametrize("entered", [59450, 59451])
def test_same_or_higher_mileage_passes(entered: int) -> None:
    ensure_odometer_not_decreased(entered, 59450, "the vehicle's recorded mileage")


def test_lower_mileage_gives_odometer_decreased() -> None:
    with pytest.raises(DomainError) as exc:
        ensure_odometer_not_decreased(59000, 59450, "the vehicle's recorded mileage")
    assert exc.value.status == 422
    assert exc.value.code == "ODOMETER_DECREASED"
    assert exc.value.detail == (
        "The entered mileage (59,000 km) cannot be lower than the vehicle's recorded mileage (59,450 km)."
    )


# ------------------------------------------------------ fuel level and odometer (400)


def _pickup_body(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "odometerKm": 59450,
        "fuelLevelPercent": 90,
        "items": [{"code": code, "ok": True} for code in ALL_CODES],
    }
    body.update(overrides)
    return body


@pytest.mark.parametrize("fuel", [0, 100])
def test_fuel_level_bounds_are_accepted(fuel: int) -> None:
    request = PickupRequest.model_validate(_pickup_body(fuelLevelPercent=fuel))
    assert request.fuel_level_percent == fuel


@pytest.mark.parametrize("fuel", [-1, 101])
def test_fuel_level_outside_0_100_is_rejected(fuel: int) -> None:
    with pytest.raises(ValidationError):
        PickupRequest.model_validate(_pickup_body(fuelLevelPercent=fuel))


def test_negative_odometer_is_rejected() -> None:
    with pytest.raises(ValidationError):
        PickupRequest.model_validate(_pickup_body(odometerKm=-1))


def test_pickup_request_reads_the_openapi_example() -> None:
    request = PickupRequest.model_validate(
        _pickup_body(items=[{"code": "CLEANLINESS", "ok": False, "note": "Stain on the rear seat"}])
    )
    assert request.odometer_km == 59450
    assert request.items[0].note == "Stain on the rear seat"


# --------------------------------------------------- trip distance (US-27 AC3/AC4)


def test_trip_km_is_return_minus_pickup() -> None:
    assert trip_km(59450, 60020) == 570


def test_trip_km_zero_when_vehicle_did_not_move() -> None:
    assert trip_km(59450, 59450) == 0


def test_return_mileage_lower_than_pickup_gives_odometer_decreased() -> None:
    with pytest.raises(DomainError) as exc:
        trip_km(59450, 59300)
    assert exc.value.code == "ODOMETER_DECREASED"
    assert (
        exc.value.detail
        == "The entered mileage (59,300 km) cannot be lower than the pickup mileage (59,450 km)."
    )


@pytest.mark.parametrize(
    ("trip", "estimated", "expected"),
    [
        (131, 100, True),  # AC3
        (130, 100, False),  # AC4: exactly 30% more is still within the limit
        (100, 100, False),
        (570, 400, True),  # openapi.yaml return example
        (520, 400, False),
        (1, 0, True),
        (0, 0, False),
    ],
)
def test_km_limit_exceeded(trip: int, estimated: int, expected: bool) -> None:
    assert is_km_limit_exceeded(trip, estimated) is expected
