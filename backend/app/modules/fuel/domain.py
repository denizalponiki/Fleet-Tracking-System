"""Entities, value objects and business rules of the fuel module. Raise app.shared.problems.DomainError with an ErrorCode."""

from decimal import ROUND_HALF_UP, Decimal

from app.shared.problems import DomainError

_CENTS = Decimal("0.01")


def unit_price(liters: Decimal, total_price: Decimal) -> Decimal:
    """TRY per litre, rounded half up to 2 decimals (US-29 AC1)."""
    return (total_price / liters).quantize(_CENTS, rounding=ROUND_HALF_UP)


def _litres(value: Decimal) -> str:
    """60.00 -> "60", 120.0 -> "120", 62.50 -> "62.5": the message is shown to users as it is."""
    return f"{value.normalize():f}"


def check_tank_capacity(liters: Decimal, tank_capacity_liters: Decimal, plate: str) -> None:
    """A receipt cannot hold more fuel than the tank (US-29 AC3, REQ-FUE-01)."""
    if liters > tank_capacity_liters:
        raise DomainError(
            422,
            "FUEL_EXCEEDS_TANK",
            f"The tank of {plate} holds {_litres(tank_capacity_liters)} L; the receipt shows {_litres(liters)} L.",
        )
