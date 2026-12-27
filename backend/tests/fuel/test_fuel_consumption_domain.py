"""US-30, US-31 · consumption, baseline and spike rules (docs/test_plans_and_coverage.md §6.6)."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.fuel import domain
from app.shared.problems import DomainError


def full(km: int, liters: str) -> domain.Fill:
    return domain.Fill(uuid4(), km, Decimal(liters), True)


def partial(km: int, liters: str) -> domain.Fill:
    return domain.Fill(uuid4(), km, Decimal(liters), False)


def history(*per_100km: str, every_km: int = 500) -> list[domain.Fill]:
    """A first full tank at 10,000 km, then one full tank per value, `every_km` apart."""
    fills = [full(10_000, "50")]
    for n, value in enumerate(per_100km, start=1):
        fills.append(full(10_000 + n * every_km, str(Decimal(value) * every_km / 100)))
    return fills


def spike_after(*values: str):
    completed = domain.intervals(history(*values))
    return domain.detect_spike(completed[-1], completed[:-1], set())


# ------------------------------------------------------------------ US-30 · consumption


def test_tc_fuel_05_two_full_tanks_500_km_apart_with_40_litres_give_8_l_per_100_km():
    [interval] = domain.intervals([full(10_000, "45"), full(10_500, "40")])
    assert (interval.from_km, interval.to_km, interval.km) == (10_000, 10_500, 500)
    assert interval.l_per_100km == Decimal("8")


def test_tc_fuel_14_partial_fill_joins_the_next_full_tank():
    [interval] = domain.intervals([full(10_000, "50"), partial(10_200, "15"), full(10_500, "25")])
    assert interval.liters == Decimal("40")
    assert interval.l_per_100km == Decimal("8")


def test_no_full_tank_pair_gives_no_interval():
    assert domain.intervals([]) == []
    assert domain.intervals([full(10_000, "50")]) == []
    assert domain.intervals([partial(10_000, "20"), partial(10_300, "20")]) == []


def test_fills_before_the_first_full_tank_are_ignored():
    [interval] = domain.intervals([partial(9_800, "30"), full(10_000, "50"), full(10_500, "40")])
    assert interval.liters == Decimal("40")


def test_a_second_full_tank_at_the_same_mileage_closes_no_interval():
    fills = [full(10_000, "50"), full(10_000, "3"), full(10_500, "40")]
    [interval] = domain.intervals(fills)
    assert (interval.from_km, interval.liters) == (10_000, Decimal("40"))


def test_intervals_follow_mileage_not_input_order():
    later, earlier = full(10_500, "40"), full(10_000, "50")
    [interval] = domain.intervals([later, earlier])
    assert interval.end_receipt_id == later.receipt_id


# ------------------------------------------------------------------ US-31 · baseline and spike


def test_tc_fuel_13_baseline_is_the_all_time_average_of_the_intervals():
    completed = domain.intervals(history("7.0", "8.0", "9.0", "8.0"))
    assert domain.baseline(completed, set()) == Decimal("8")


def test_tc_fuel_10_fewer_than_3_intervals_flag_no_spike():
    assert spike_after("8.0", "8.0", "12.0") is None


def test_tc_fuel_06_and_11_more_than_25_percent_above_is_a_spike():
    spike = spike_after("8.0", "8.0", "8.0", "10.1")
    assert spike == domain.Spike(
        measured=Decimal("10.10"), baseline=Decimal("8.00"), deviation_percent=Decimal("26.25")
    )


def test_tc_fuel_19_a_spike_too_large_for_the_columns_is_stored_at_the_ceiling():
    # Baseline 8 L/100 km, then a full tank of 48 L only 5 km later: 960 L/100 km, +11,900 %.
    fills = history("8.0", "8.0", "8.0")
    fills.append(full(fills[-1].odometer_km + 5, "48"))
    completed = domain.intervals(fills)
    spike = domain.detect_spike(completed[-1], completed[:-1], set())
    assert spike == domain.Spike(
        measured=Decimal("960.00"), baseline=Decimal("8.00"), deviation_percent=domain.MAX_STORED_VALUE
    )


def test_a_measured_value_above_the_ceiling_is_stored_at_the_ceiling():
    fills = history("8.0", "8.0", "8.0")
    fills.append(full(fills[-1].odometer_km + 1, "120"))  # 12,000 L/100 km
    completed = domain.intervals(fills)
    spike = domain.detect_spike(completed[-1], completed[:-1], set())
    assert spike is not None
    assert spike.measured == domain.MAX_STORED_VALUE
    assert spike.deviation_percent == domain.MAX_STORED_VALUE


def test_tc_fuel_07_exactly_25_percent_above_is_not_a_spike():
    assert spike_after("8.0", "8.0", "8.0", "10.0") is None


def test_tc_fuel_12_a_flagged_interval_stays_out_of_the_baseline():
    completed = domain.intervals(history("8.0", "8.0", "8.0", "12.0", "10.1"))
    flagged = {completed[3].end_receipt_id}  # the 12.0 interval was flagged when it was saved
    assert domain.baseline(completed[:4], flagged) == Decimal("8")
    spike = domain.detect_spike(completed[4], completed[:4], flagged)
    assert spike is not None and spike.measured == Decimal("10.10")
    # Counted in, the baseline would be 9.0 and 10.1 would pass.
    assert domain.detect_spike(completed[4], completed[:4], set()) is None


def test_flagged_intervals_do_not_count_towards_the_3_needed():
    completed = domain.intervals(history("8.0", "8.0", "20.0", "12.0"))
    flagged = {completed[2].end_receipt_id}
    assert domain.detect_spike(completed[3], completed[:3], flagged) is None


# ------------------------------------------------------------------ REQ-FUE-01 · odometer


def test_odometer_at_or_above_the_vehicle_and_the_last_receipt_is_accepted():
    domain.check_odometer(60_020, vehicle_km=60_020, last_receipt_km=None)
    domain.check_odometer(60_100, vehicle_km=59_450, last_receipt_km=60_100)
    domain.check_odometer(60_500, vehicle_km=59_450, last_receipt_km=60_100)


def test_odometer_below_the_vehicle_mileage_is_rejected():
    with pytest.raises(DomainError) as error:
        domain.check_odometer(1, vehicle_km=59_450, last_receipt_km=None)
    assert (error.value.status, error.value.code) == (422, "ODOMETER_DECREASED")
    assert error.value.detail == (
        "The receipt mileage (1 km) cannot be lower than the vehicle's recorded mileage (59,450 km)."
    )


def test_odometer_below_the_previous_receipt_is_rejected():
    with pytest.raises(DomainError) as error:
        domain.check_odometer(59_900, vehicle_km=59_450, last_receipt_km=60_100)
    assert error.value.code == "ODOMETER_DECREASED"
    assert (
        error.value.detail
        == "The receipt mileage (59,900 km) is lower than the previous receipt (60,100 km)."
    )


# ------------------------------------------------------------------ NFR-PERF-02 · list periods


def test_period_defaults_to_the_last_92_days():
    assert domain.resolve_period(None, None, date(2026, 12, 23)) == (date(2026, 9, 22), date(2026, 12, 23))


def test_period_keeps_the_dates_given():
    assert domain.resolve_period(date(2026, 12, 1), date(2026, 12, 23), date(2027, 1, 1)) == (
        date(2026, 12, 1),
        date(2026, 12, 23),
    )


@pytest.mark.parametrize(
    ("start", "end"),
    [(date(2026, 12, 23), date(2026, 12, 1)), (date(2025, 12, 1), date(2026, 12, 23))],
    ids=["to-before-from", "longer-than-366-days"],
)
def test_invalid_period_is_rejected(start, end):
    with pytest.raises(DomainError) as error:
        domain.resolve_period(start, end, date(2026, 12, 23))
    assert (error.value.status, error.value.code) == (400, "VALIDATION_ERROR")


# ------------------------------------------------------------------ REQ-FUE-01 · implausible jump


def test_a_jump_of_exactly_10000_km_is_accepted():
    domain.check_odometer(69_450, vehicle_km=59_450, last_receipt_km=None)
    domain.check_odometer(70_100, vehicle_km=59_450, last_receipt_km=60_100)


@pytest.mark.parametrize(
    ("odometer_km", "last_receipt_km", "detail"),
    [
        (
            69_451,
            None,
            "The receipt mileage (69,451 km) is 10,001 km above the vehicle's recorded mileage (59,450 km); "
            "at most 10,000 km is accepted. Check the reading.",
        ),
        (
            9_999_999,
            60_100,
            "The receipt mileage (9,999,999 km) is 9,939,899 km above the previous receipt (60,100 km); "
            "at most 10,000 km is accepted. Check the reading.",
        ),
    ],
    ids=["over-the-vehicle", "typo-over-the-last-receipt"],
)
def test_a_jump_of_more_than_10000_km_is_rejected_on_odometer_km(odometer_km, last_receipt_km, detail):
    with pytest.raises(DomainError) as error:
        domain.check_odometer(odometer_km, vehicle_km=59_450, last_receipt_km=last_receipt_km)
    assert (error.value.status, error.value.code, error.value.detail) == (400, "VALIDATION_ERROR", detail)
    assert error.value.extensions["errors"] == [{"field": "odometerKm", "message": detail}]
