"""T-51.4 · A fuel receipt is saved with its unit price and updates the consumption (US-29, US-30, AC1)."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from tests.integration.conftest import VEHICLE_102, Api, reservation, trip_window


def _receipt(km: int, liters: float, total: float, at: datetime, *, full: bool = True) -> dict:
    return {
        "vehicleId": VEHICLE_102,
        "liters": liters,
        "totalPrice": total,
        "odometerKm": km,
        "fullTank": full,
        "filledAt": at.isoformat(),
    }


def test_receipt_is_stored_with_its_unit_price_and_updates_the_consumption(api: Api):
    driver, manager = api.login("driver"), api.login("manager")
    start, end = trip_window()
    booked = api.post("/reservations", driver, reservation(api.location_id("Konya", driver), start, end))
    assert booked.status_code == 201, booked.text
    during_trip = datetime.fromisoformat(start) + timedelta(hours=1)

    first = api.post("/fuel-receipts", driver, _receipt(59_500, 45, 1980, during_trip))
    assert first.status_code == 201, first.text
    before = api.get(f"/vehicles/{VEHICLE_102}/consumption", manager).json()
    assert before["segments"] == [] and before["averageLPer100Km"] is None

    second = api.post(
        "/fuel-receipts", driver, _receipt(60_000, 48.5, 2134, during_trip + timedelta(hours=3))
    )

    assert second.status_code == 201, second.text
    assert second.json()["unitPrice"] == 44.0
    assert second.json()["anomaly"] is None
    stored = "SELECT total_price / liters FROM fuel_receipt WHERE id = CAST(:id AS uuid)"
    assert round(float(api.scalar(stored, id=second.json()["id"])), 2) == 44.0
    after = api.get(f"/vehicles/{VEHICLE_102}/consumption", manager).json()
    assert after["segments"] == [
        {"fromKm": 59_500, "toKm": 60_000, "liters": 48.5, "lPer100Km": 9.7, "anomalous": False}
    ]
    assert after["averageLPer100Km"] == 9.7


def test_rejected_receipts_leave_nothing_in_the_database(api: Api):
    driver = api.login("driver")
    now = datetime.now(UTC)

    too_much = api.post("/fuel-receipts", driver, _receipt(59_500, 120, 5000, now))
    below_mileage = api.post("/fuel-receipts", driver, _receipt(1, 30, 1300, now))

    assert (too_much.status_code, too_much.json()["code"]) == (422, "FUEL_EXCEEDS_TANK")
    assert (below_mileage.status_code, below_mileage.json()["code"]) == (422, "ODOMETER_DECREASED")
    assert api.scalar("SELECT count(*) FROM fuel_receipt") == 0


def test_a_spike_too_large_for_the_columns_is_saved_at_the_ceiling(api: Api):
    """TC-FUEL-19: 960 L/100 km against a baseline of 8 (+11,900 %) must not break the insert."""
    driver, manager = api.login("driver"), api.login("manager")
    start, end = trip_window()
    booked = api.post("/reservations", driver, reservation(api.location_id("Konya", driver), start, end))
    assert booked.status_code == 201, booked.text
    at = datetime.fromisoformat(start) + timedelta(minutes=30)
    for n, km in enumerate((59_500, 60_000, 60_500, 61_000)):
        liters = 45 if n == 0 else 40  # 8 L/100 km over every 500 km
        saved = api.post(
            "/fuel-receipts", driver, _receipt(km, liters, liters * 44, at + timedelta(minutes=n))
        )
        assert saved.status_code == 201, saved.text

    spike = api.post("/fuel-receipts", driver, _receipt(61_005, 48, 2112, at + timedelta(minutes=10)))

    assert spike.status_code == 201, spike.text
    assert spike.json()["anomaly"] is not None
    stored = api.scalar(
        "SELECT deviation_percent FROM fuel_anomaly WHERE receipt_id = CAST(:id AS uuid)",
        id=spike.json()["id"],
    )
    assert float(stored) == 9999.99
    # The trip starts 2 hours from now, so after 22:00 in Istanbul the receipt falls on tomorrow, which the
    # default period (up to today) leaves out. Ask for the receipt's own day so the test passes at any hour.
    day = (at + timedelta(minutes=10)).astimezone(ZoneInfo("Europe/Istanbul")).date().isoformat()
    anomalies = api.get(f"/fuel/anomalies?from={day}&to={day}", manager).json()
    listed = next(a for a in anomalies if a["receiptId"] == spike.json()["id"])
    assert (listed["measuredLPer100Km"], listed["deviationPercent"]) == (960.0, 9999.99)
