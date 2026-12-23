"""T-51.3 · A return past the service limit raises the alert and moves the vehicle to maintenance
(US-13, US-27, AC1)."""

from tests.integration.conftest import CHECKLIST, VEHICLE_102, Api, reservation, trip_window

PICKUP_KM = 59_450


def _picked_up_trip(api: Api) -> tuple[dict, str]:
    driver = api.login("driver")
    start, end = trip_window()
    booked = api.post("/reservations", driver, reservation(api.location_id("Konya", driver), start, end))
    assert booked.status_code == 201, booked.text
    reservation_id = booked.json()["id"]
    pickup = api.post(
        f"/reservations/{reservation_id}/pickup",
        driver,
        {"odometerKm": PICKUP_KM, "fuelLevelPercent": 90, "items": CHECKLIST},
    )
    assert pickup.status_code == 201, pickup.text
    return driver, reservation_id


def _status(api: Api) -> str:
    return api.scalar("SELECT status FROM vehicle WHERE id = CAST(:v AS uuid)", v=VEHICLE_102)


def _open_alerts(api: Api, level: str) -> int:
    sql = (
        "SELECT count(*) FROM maintenance_alert "
        "WHERE vehicle_id = CAST(:v AS uuid) AND status = 'OPEN' AND level = :level"
    )
    return api.scalar(sql, v=VEHICLE_102, level=level)


def test_return_past_the_oil_change_limit_raises_the_alert_and_blocks_the_vehicle(api: Api):
    driver, reservation_id = _picked_up_trip(api)
    assert _status(api) == "IN_USE"

    returned = api.post(
        f"/reservations/{reservation_id}/return",
        driver,
        {"odometerKm": 60_020, "fuelLevelPercent": 40, "items": CHECKLIST},
    )

    assert returned.status_code in (200, 201), returned.text
    assert _status(api) == "IN_MAINTENANCE"
    assert _open_alerts(api, "DUE") == 1
    rule = (
        "SELECT r.code FROM maintenance_alert a JOIN maintenance_rule r ON r.id = a.rule_id "
        "WHERE a.vehicle_id = CAST(:v AS uuid) AND a.level = 'DUE'"
    )
    assert api.scalar(rule, v=VEHICLE_102) == "OIL_CHANGE"
    assert api.scalar("SELECT odometer_km FROM vehicle WHERE id = CAST(:v AS uuid)", v=VEHICLE_102) == 60_020

    officer = api.login("maintenance")
    alerts = api.get("/maintenance/alerts", officer, status="OPEN").json()["content"]
    assert [a["plate"] for a in alerts if a["vehicleId"] == VEHICLE_102] == ["06 FS 102"]


def test_return_under_the_limit_leaves_the_vehicle_available(api: Api):
    driver, reservation_id = _picked_up_trip(api)

    returned = api.post(
        f"/reservations/{reservation_id}/return",
        driver,
        {"odometerKm": 59_800, "fuelLevelPercent": 60, "items": CHECKLIST},
    )

    assert returned.status_code in (200, 201), returned.text
    assert _status(api) == "AVAILABLE"
    # 200 km before the oil change only a DUE_SOON reminder may open; nothing blocks the vehicle.
    assert _open_alerts(api, "DUE") == 0
