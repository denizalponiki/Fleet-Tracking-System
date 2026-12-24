"""US-30, US-31 and receipt checks through the API (docs/test_plans_and_coverage.md §6.6).

Routes, validation and error handlers are real; the database, the vehicle module and the
reservation facade are replaced through dependency overrides (as in test_fuel_receipts_api.py).
"""

from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.modules.fuel import router as fuel_router
from app.modules.fuel.service import UserInfo, VehicleFuelInfo
from app.shared.security import Role, issue_token
from tests.fuel.fakes import FakeFuelReceiptRepository

VEHICLE_ID = UUID("0b6f1c2a-0000-4000-8000-000000000102")
OTHER_ID = UUID("0b6f1c2a-0000-4000-8000-000000000103")
VEHICLES = {
    VEHICLE_ID: VehicleFuelInfo(VEHICLE_ID, "06 FS 102", Decimal("90"), odometer_km=59_450),
    OTHER_ID: VehicleFuelInfo(OTHER_ID, "06 FS 103", Decimal("50"), odometer_km=12_300),
}
DRIVER = {"Authorization": f"Bearer {issue_token(uuid4(), Role.STAFF)}"}
MANAGER = {"Authorization": f"Bearer {issue_token(uuid4(), Role.FLEET_MANAGER)}"}


class Reservations:
    """Stands in for reservation_api.has_reservation_at; covers every moment unless told otherwise."""

    def __init__(self):
        self.covered = True
        self.asked = []

    def __call__(self, vehicle_id, at):
        self.asked.append((vehicle_id, at))
        return self.covered


@pytest.fixture
def repo():
    return FakeFuelReceiptRepository()


@pytest.fixture
def reservations():
    return Reservations()


@pytest.fixture
def api(app, client, repo, reservations):
    app.dependency_overrides[fuel_router.get_repository] = lambda: repo
    app.dependency_overrides[fuel_router.get_reservation_check] = lambda: reservations
    app.dependency_overrides[fuel_router.get_vehicle_lookup] = lambda: VEHICLES.get
    app.dependency_overrides[fuel_router.get_user_lookup] = lambda: (
        lambda user_id: UserInfo(user_id, "Demo Driver")
    )
    app.dependency_overrides[fuel_router.get_user_name_lookup] = lambda: lambda user_id: "Demo Driver"
    yield client
    app.dependency_overrides.clear()


def receipt(
    km: int,
    liters: float,
    *,
    full: bool = True,
    price: float | None = None,
    day: int = 10,
    vehicle=VEHICLE_ID,
):
    return {
        "vehicleId": str(vehicle),
        "liters": liters,
        "totalPrice": price if price is not None else round(liters * 44, 2),
        "odometerKm": km,
        "fullTank": full,
        "filledAt": f"2026-12-{day:02d}T12:00:00+03:00",
    }


def post(api, body):
    return api.post("/api/v1/fuel-receipts", json=body, headers=DRIVER)


def assert_problem(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["code"] == code
    return response.json()["detail"]


# ------------------------------------------------------------------ duplicates and mileage


def test_the_same_receipt_cannot_be_recorded_twice(api, repo):
    assert post(api, receipt(60_020, 48.5, price=2134)).status_code == 201

    detail = assert_problem(post(api, receipt(60_020, 48.5, price=2134)), 409, "DUPLICATE_FUEL_RECEIPT")
    assert detail == (
        "This receipt is already recorded for 06 FS 102: 48.5 L for 2,134.00 TL at 60,020 km, "
        "filled at 10 Dec 2026, 12:00."
    )
    assert len(repo.saved) == 1


def test_a_different_fill_at_the_same_mileage_is_not_a_duplicate(api, repo):
    assert post(api, receipt(60_020, 48.5, price=2134)).status_code == 201
    assert post(api, receipt(60_020, 3.0, full=True)).status_code == 201
    assert len(repo.saved) == 2


def test_odometer_below_the_vehicle_mileage_is_rejected(api, repo):
    detail = assert_problem(post(api, receipt(1, 40)), 422, "ODOMETER_DECREASED")
    assert "(59,450 km)" in detail
    assert repo.saved == []


def test_odometer_below_the_previous_receipt_is_rejected(api, repo):
    assert post(api, receipt(60_100, 40)).status_code == 201

    detail = assert_problem(post(api, receipt(59_900, 30, day=11)), 422, "ODOMETER_DECREASED")
    assert detail == "The receipt mileage (59,900 km) is lower than the previous receipt (60,100 km)."
    assert len(repo.saved) == 1


def test_a_typo_in_the_mileage_is_rejected_and_the_vehicle_stays_usable(api, repo):
    assert post(api, receipt(60_100, 40)).status_code == 201

    response = post(api, receipt(9_999_999, 30, day=11))

    assert response.status_code == 400, response.text
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["errors"][0]["field"] == "odometerKm"
    assert len(repo.saved) == 1
    # The typo was not saved, so the next correct receipt is still accepted.
    assert post(api, receipt(60_600, 35, day=12)).status_code == 201


# ------------------------------------------------------------------ US-31 · anomalies when saving


def test_tc_fuel_08_and_15_first_receipt_outside_any_reservation_is_saved_and_flagged(
    api, repo, reservations
):
    reservations.covered = False

    response = post(api, receipt(60_020, 48.5))

    assert response.status_code == 201
    anomaly = response.json()["anomaly"]
    assert anomaly["type"] == "OUTSIDE_RESERVATION"
    assert (anomaly["plate"], anomaly["receiptId"]) == ("06 FS 102", response.json()["id"])
    assert anomaly["measuredLPer100Km"] is None
    assert reservations.asked[0][0] == VEHICLE_ID
    assert len(repo.saved) == 1 and len(repo.anomalies) == 1


def test_receipt_inside_a_reservation_has_no_anomaly(api, repo):
    response = post(api, receipt(60_020, 48.5))
    assert response.status_code == 201
    assert response.json()["anomaly"] is None
    assert repo.anomalies == {}


def record_history(api, *per_100km: str):
    """Full tank at 60,000 km, then one full tank every 500 km with the given L/100 km."""
    post(api, receipt(60_000, 50, day=1))
    responses = []
    for n, value in enumerate(per_100km, start=1):
        responses.append(post(api, receipt(60_000 + 500 * n, float(Decimal(value) * 5), day=1 + n)))
    return responses


def test_tc_fuel_11_spike_after_three_intervals_is_saved_and_flagged(api, repo):
    *_, last = record_history(api, "8.0", "8.0", "8.0", "10.1")

    assert last.status_code == 201
    anomaly = last.json()["anomaly"]
    assert anomaly["type"] == "CONSUMPTION_SPIKE"
    assert (anomaly["measuredLPer100Km"], anomaly["baselineLPer100Km"], anomaly["deviationPercent"]) == (
        10.1,
        8.0,
        26.25,
    )


def test_tc_fuel_07_exactly_25_percent_is_not_flagged(api):
    *_, last = record_history(api, "8.0", "8.0", "8.0", "10.0")
    assert last.json()["anomaly"] is None


def test_tc_fuel_10_two_intervals_are_not_enough_for_a_spike(api):
    *_, last = record_history(api, "8.0", "8.0", "12.0")
    assert last.json()["anomaly"] is None


def test_tc_fuel_12_flagged_interval_stays_out_of_the_baseline(api):
    *_, twelve, ten_one = record_history(api, "8.0", "8.0", "8.0", "12.0", "10.1")
    assert twelve.json()["anomaly"]["type"] == "CONSUMPTION_SPIKE"
    assert ten_one.json()["anomaly"]["baselineLPer100Km"] == 8.0


def test_a_spike_outside_a_reservation_is_stored_as_the_spike(api, reservations):
    record_history(api, "8.0", "8.0", "8.0")
    reservations.covered = False
    response = post(api, receipt(62_000, 60.0, day=20))
    assert response.json()["anomaly"]["type"] == "CONSUMPTION_SPIKE"


def test_a_partial_fill_is_only_checked_against_reservations(api, reservations):
    record_history(api, "8.0", "8.0", "8.0")
    reservations.covered = False
    response = post(api, receipt(61_600, 60.0, full=False, day=20))
    assert response.json()["anomaly"]["type"] == "OUTSIDE_RESERVATION"


# ------------------------------------------------------------------ US-30 · receipt list


def test_receipts_of_the_vehicle_are_listed_newest_first_with_their_anomaly(api, reservations):
    post(api, receipt(60_020, 40, day=5))
    reservations.covered = False
    post(api, receipt(60_400, 30, day=9))
    post(api, receipt(12_400, 20, day=7, vehicle=OTHER_ID))

    response = api.get(
        f"/api/v1/vehicles/{VEHICLE_ID}/fuel-receipts",
        params={"from": "2026-12-01", "to": "2026-12-31"},
        headers=MANAGER,
    )

    assert response.status_code == 200
    rows = response.json()
    assert [r["odometerKm"] for r in rows] == [60_400, 60_020]
    assert rows[0]["anomaly"]["type"] == "OUTSIDE_RESERVATION"
    assert rows[1]["anomaly"] is None
    assert rows[0]["recordedBy"]["fullName"] == "Demo Driver"
    assert rows[1]["unitPrice"] == 44.0


def test_receipt_list_uses_local_calendar_days(api):
    post(api, {**receipt(60_020, 40), "filledAt": "2026-12-09T22:30:00+00:00"})  # 10 Dec, 01:30 in Istanbul

    def listed(day):
        params = {"from": day, "to": day}
        return api.get(f"/api/v1/vehicles/{VEHICLE_ID}/fuel-receipts", params=params, headers=MANAGER).json()

    assert len(listed("2026-12-10")) == 1
    assert listed("2026-12-09") == []


@pytest.mark.parametrize(
    "params",
    [{"from": "2026-12-20", "to": "2026-12-01"}, {"from": "2025-01-01", "to": "2026-12-01"}],
    ids=["to-before-from", "longer-than-366-days"],
)
def test_invalid_period_is_rejected(api, params):
    response = api.get(f"/api/v1/vehicles/{VEHICLE_ID}/fuel-receipts", params=params, headers=MANAGER)
    assert_problem(response, 400, "VALIDATION_ERROR")


@pytest.mark.parametrize("path", ["fuel-receipts", "consumption"])
def test_unknown_vehicle_is_404(api, path):
    assert_problem(api.get(f"/api/v1/vehicles/{uuid4()}/{path}", headers=MANAGER), 404, "NOT_FOUND")


@pytest.mark.parametrize("path", ["fuel-receipts", "consumption"])
def test_history_needs_a_token(api, path):
    assert api.get(f"/api/v1/vehicles/{VEHICLE_ID}/{path}").status_code == 401


# ------------------------------------------------------------------ US-30 · consumption


def test_tc_fuel_05_consumption_between_two_full_tanks(api):
    post(api, receipt(60_000, 45, day=1))
    post(api, receipt(60_500, 40, day=2))

    body = api.get(f"/api/v1/vehicles/{VEHICLE_ID}/consumption", headers=MANAGER).json()

    assert body["averageLPer100Km"] == 8.0
    assert (body["totalLiters"], body["totalKm"]) == (40.0, 500)
    assert body["segments"] == [
        {"fromKm": 60_000, "toKm": 60_500, "liters": 40.0, "lPer100Km": 8.0, "anomalous": False}
    ]
    assert body["baselineLPer100Km"] is None  # fewer than 3 intervals


def test_us_30_ac3_no_full_tank_pair_gives_no_value_and_no_error(api):
    post(api, receipt(60_000, 45, day=1))

    response = api.get(f"/api/v1/vehicles/{VEHICLE_ID}/consumption", headers=MANAGER)

    assert response.status_code == 200
    body = response.json()
    assert body["averageLPer100Km"] is None and body["segments"] == [] and body["totalKm"] == 0


def test_tc_fuel_13_baseline_and_flagged_segment_in_the_summary(api):
    record_history(api, "7.0", "8.0", "9.0", "8.0", "12.0")

    body = api.get(f"/api/v1/vehicles/{VEHICLE_ID}/consumption", headers=MANAGER).json()

    assert body["baselineLPer100Km"] == 8.0  # 7, 8, 9, 8; the flagged 12.0 stays out
    assert [s["anomalous"] for s in body["segments"]] == [False, False, False, False, True]


def test_consumption_period_keeps_only_intervals_ending_in_it_but_baseline_is_all_time(api):
    record_history(api, "8.0", "8.0", "8.0", "9.0")  # intervals end on 2, 3, 4 and 5 Dec

    params = {"from": "2026-12-05", "to": "2026-12-05"}
    body = api.get(f"/api/v1/vehicles/{VEHICLE_ID}/consumption", params=params, headers=MANAGER).json()

    assert (body["from"], body["to"]) == ("2026-12-05", "2026-12-05")
    assert [s["lPer100Km"] for s in body["segments"]] == [9.0]
    assert body["averageLPer100Km"] == 9.0
    assert body["baselineLPer100Km"] == 8.25


# ------------------------------------------------------------------ US-31 · anomaly list


def test_tc_fuel_09_staff_cannot_list_anomalies(api):
    assert_problem(api.get("/api/v1/fuel/anomalies", headers=DRIVER), 403, "FORBIDDEN")


def test_manager_lists_anomalies_of_the_fleet_and_of_one_vehicle(api, reservations):
    reservations.covered = False
    post(api, receipt(60_020, 40, day=5))
    post(api, receipt(12_400, 20, day=7, vehicle=OTHER_ID))
    params = {"from": "2026-12-01", "to": "2026-12-31"}

    fleet = api.get("/api/v1/fuel/anomalies", params=params, headers=MANAGER).json()
    one = api.get(
        "/api/v1/fuel/anomalies", params={**params, "vehicleId": str(OTHER_ID)}, headers=MANAGER
    ).json()

    assert [(a["plate"], a["type"]) for a in fleet] == [
        ("06 FS 103", "OUTSIDE_RESERVATION"),
        ("06 FS 102", "OUTSIDE_RESERVATION"),
    ]
    assert [a["plate"] for a in one] == ["06 FS 103"]


def test_anomaly_list_rejects_an_invalid_period(api):
    params = {"from": "2026-12-20", "to": "2026-12-01"}
    assert_problem(api.get("/api/v1/fuel/anomalies", params=params, headers=MANAGER), 400, "VALIDATION_ERROR")
