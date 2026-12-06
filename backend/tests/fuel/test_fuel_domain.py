"""US-29 · unit tests for the fuel business rules (docs/test_plans_and_coverage.md TC-FUEL-01, TC-FUEL-03)."""

from decimal import Decimal

import pytest

from app.modules.fuel.domain import check_tank_capacity, unit_price
from app.shared.problems import DomainError

# ------------------------------------------------------------------ TC-FUEL-01 · unit price


def test_unit_price_is_total_divided_by_litres():
    # openapi.yaml example receipt: 2134.00 TRY for 48.5 L
    assert unit_price(Decimal("48.5"), Decimal("2134.00")) == Decimal("44.00")


def test_unit_price_is_rounded_to_two_decimals_half_up():
    # 100 / 3 = 33.333... -> 33.33 ; 2.5 / 2 = 1.25 ; 1.005 / 1 -> 1.01 (half up, not banker's rounding)
    assert unit_price(Decimal("3"), Decimal("100")) == Decimal("33.33")
    assert unit_price(Decimal("1"), Decimal("1.005")) == Decimal("1.01")


# ------------------------------------------------------------------ TC-FUEL-03 · tank capacity


def test_litres_below_tank_capacity_are_accepted():
    check_tank_capacity(Decimal("48.5"), Decimal("90"), plate="06 FS 102")  # does not raise


def test_litres_equal_to_tank_capacity_are_accepted():
    # boundary: a completely empty tank filled to the brim is still possible
    check_tank_capacity(Decimal("90"), Decimal("90"), plate="06 FS 102")


def test_litres_above_tank_capacity_raise_fuel_exceeds_tank():
    with pytest.raises(DomainError) as exc_info:
        check_tank_capacity(Decimal("120"), Decimal("90"), plate="06 FS 102")

    error = exc_info.value
    assert error.status == 422
    assert error.code == "FUEL_EXCEEDS_TANK"
    assert "06 FS 102" in error.detail
    assert "90" in error.detail and "120" in error.detail


def test_litres_just_above_tank_capacity_are_rejected():
    # boundary: 0.01 L over the limit is already physically impossible
    with pytest.raises(DomainError):
        check_tank_capacity(Decimal("90.01"), Decimal("90"), plate="06 FS 102")
