# Fleet Tracking System (FTS) · Sprint 3 MVP Demo Scenario & PO Delivery Log

| | |
|---|---|
| Product Owner | Ahmet Can Vurmaz |
| Sprint | Sprint 3 (MVP) |
| Date | 2026-12-05 |
| Related Issue | #316 |

## 1. Identity Module Sprint 3 Delivery Summary

| Story | Summary | Issue | PR | Verification |
|---|---|---|---|---|
| **US-01** | Authentication login & JWT (`POST /auth/login`, `GET /me`) | #311 | #317 | `pytest` passed (`94.48%` cov), `ruff` & `lint-imports` green |
| **US-02** | User accounts & roles (`GET/POST /users`, `409 DUPLICATE_EMAIL`) | #312 | #318 | `pytest` passed (`95.40%` cov), `ruff` & `lint-imports` green |
| **US-03** | Driving licence registration & renewal rule (`GET/POST /drivers/{id}/licenses`) | #313 | #319 | `pytest` passed (`95.17%` cov), `ruff` & `lint-imports` green |
| **US-04** | Driving licence verification by `FLEET_MANAGER` | #314 | #320 | `pytest` passed (`95.31%` cov), `ruff` & `lint-imports` green |
| **US-05** | Driver eligibility evaluation & public facade (`identity/api.py`) | #315 | #321 | `pytest` passed (`94.84%` cov), `ruff` & `lint-imports` green |

## 2. 7-Step MVP Demo Scenario

1. **Staff Login & Session Check (`US-01`, `US-38`):** A `STAFF` user logs in via `POST /api/v1/auth/login`, receives a signed JWT, and verifies their profile via `GET /api/v1/me`.
2. **Driver Licence Registration & Verification (`US-03`, `US-04`):** The staff member registers a Class `D1` licence (`verified = false`), then a `FLEET_MANAGER` verifies it via `POST /api/v1/drivers/{driverId}/licenses/{licenseId}/verify` (`canDrive = true`).
3. **Vehicle Recommendation & Safe Blocking (`US-05`, `US-11`, `US-12`, `US-18`, `US-19`, `US-40`):** The staff member requests a trip to a predefined destination; FTS evaluates driver eligibility (`identity/api.py`) and maintenance rules, blocking vehicles with imminent service (`MAINTENANCE_DUE`) and recommending an eligible vehicle.
4. **Reservation & Ride Sharing (`US-20`, `US-23`, `US-24`, `US-41`):** The staff member creates a confirmed reservation (`allowRideSharing = true`), and a second staff member discovers the match via `GET /api/v1/rides/matches` and joins as a passenger.
5. **Digital Handover — Pickup & Return (`US-26`, `US-27`):** The driver completes the pickup checklist (`ACTIVE` / `IN_USE`) and later returns the vehicle with the updated odometer (`COMPLETED`).
6. **Automatic Maintenance Alert & Release (`US-13`, `US-14`, `US-15`):** Crossing the oil-change threshold on return raises an `OPEN` alert and transitions the vehicle to `IN_MAINTENANCE`; a `MAINTENANCE_OFFICER` records the service and releases the vehicle back to `AVAILABLE`.
7. **Fuel Receipt & Fleet Overview (`US-29`, `US-39`):** A fuel receipt is logged for the trip, and the `FLEET_MANAGER` reviews updated vehicle statuses and open alerts on the dashboard.

## 3. Sprint 3 Impediment & Risk Log

| ID | Description | Impact | Mitigation / Status |
|---|---|---|---|
| **IMP-01** | Stacked PR merge order (`#317` → `#318` → `#319` → `#320` → `#321`) requires sequential review and merge into `develop`. | Medium | Each PR is scoped to a single story with green local `pytest`, `ruff`, and `lint-imports`; reviewers assigned (`Ali Eren Kurt`, `Ahmet Tarık Orhan`). |
| **IMP-02** | `US-05` HTTP endpoint resolves `vehicle.required_license_class` via `vehicle/api.py` (owned by Ali Eren Kurt). | Low | `identity/service.py` checks `vehicle/api.py` facade (`get_required_license_class` / `get_vehicle_summary`) and exposes `identity/api.py::check_driver_eligibility` for `reservation` (`US-19`, `US-20`). |
