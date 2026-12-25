"""T-51.2 · Two overlapping reservations of the same vehicle are not both accepted (US-20, AC1)."""

from datetime import date, timedelta

from tests.integration.conftest import VEHICLE_102, Api, reservation, trip_window


def _second_verified_driver(api: Api, manager: dict) -> dict:
    """The passenger gets a verified D1 licence through the API, so two different drivers compete."""
    passenger = api.login("passenger")
    me = api.get("/me", passenger).json()
    licence = api.post(
        f"/drivers/{me['id']}/licenses",
        passenger,
        {
            "licenseClass": "D1",
            "licenseNumber": "INT-D1-0002",
            "issuedAt": str(date.today() - timedelta(days=400)),
            "expiresAt": str(date.today() + timedelta(days=3000)),
        },
    )
    assert licence.status_code == 201, licence.text
    verified = api.post(f"/drivers/{me['id']}/licenses/{licence.json()['id']}/verify", manager)
    assert verified.status_code == 200, verified.text
    return passenger


def test_overlapping_reservation_of_the_same_vehicle_is_rejected(api: Api):
    driver, manager = api.login("driver"), api.login("manager")
    passenger = _second_verified_driver(api, manager)
    konya = api.location_id("Konya", driver)
    start, end = trip_window()

    first = api.post("/reservations", driver, reservation(konya, start, end))
    assert first.status_code == 201, first.text
    assert first.json()["status"] == "CONFIRMED"

    second = api.post("/reservations", passenger, reservation(konya, start, end))

    assert second.status_code == 409, second.text
    assert second.json()["code"] == "RESERVATION_CONFLICT"
    count = "SELECT count(*) FROM reservation WHERE vehicle_id = CAST(:v AS uuid) AND status <> 'CANCELLED'"
    assert api.scalar(count, v=VEHICLE_102) == 1
    owner = "SELECT requester_id::text FROM reservation WHERE vehicle_id = CAST(:v AS uuid)"
    assert api.scalar(owner, v=VEHICLE_102) == api.get("/me", driver).json()["id"]


def test_a_reservation_after_the_first_one_ends_is_accepted(api: Api):
    driver, manager = api.login("driver"), api.login("manager")
    passenger = _second_verified_driver(api, manager)
    konya = api.location_id("Konya", driver)
    start, end = trip_window(hours=4)

    assert api.post("/reservations", driver, reservation(konya, start, end)).status_code == 201
    later = reservation(konya, end, trip_window(hours=8)[1])
    response = api.post("/reservations", passenger, later)

    assert response.status_code == 201, response.text
    count = "SELECT count(*) FROM reservation WHERE vehicle_id = CAST(:v AS uuid) AND status = 'CONFIRMED'"
    assert api.scalar(count, v=VEHICLE_102) == 2
