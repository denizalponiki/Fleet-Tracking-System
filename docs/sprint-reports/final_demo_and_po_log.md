# Fleet Tracking System (FTS) · Final Live Demo Scenario & PO Acceptance Log

| | |
|---|---|
| **Product Owner** | Ahmet Can Vurmaz |
| **Sprint** | Final / Sprint 4 |
| **Date** | 2026-12-25 |
| **Related Docs / PRs** | `docs/srs/traceability_matrix.md`, `docs/openapi.yaml` (v1.1.0), PR #367, PR #382, PR #390 |

## 1. Final / Sprint 4 Delivery Summary

| Story / Item | Summary | Issue | PR | Verification |
|---|---|---|---|---|
| **US-02** (enhancement) | Password reset endpoint (`PUT /users/{userId}/password`) for `FLEET_MANAGER`, OpenAPI bumped to `1.1.0`, `schema.d.ts` updated, and frontend password-reset screen added | #380 | #382, #392 | `backend/tests/test_identity_us02.py`; Backend Tests, Compose Smoke, Frontend CI, OpenAPI Lint green |
| **US-03** (enhancement) | Stricter driving licence validation (years `1950–2100`, alphanumeric / Turkish letters / spaces / hyphens only on `licenseNumber`) | #381 | #382 | `backend/tests/test_identity_us03.py`; Backend Tests, Compose Smoke, Frontend CI, OpenAPI Lint green |
| **Identity UI** | Users and licences screen, mobile layout, and input checks | #77 | #379 | Approved, CI 4/4 green |
| **US-06** | Update driver profile (`PUT /drivers/{id}`, `1 SP`, `Could`) deferred out of Final scope; OpenAPI contract remains defined | #91 | — | Marked deferred in backlog / `#91` and `traceability_matrix.md` |
| **US-09** | Vehicle update and status transition endpoints + frontend vehicle details, damage reports, and number plates | #94, #156 | #378, #385 | Approved, CI green (`TC-MNT-10`) |
| **US-10, US-16, US-17** | Final sprint vehicle/maintenance rules, maintenance calendar, maintenance records history, and mileage limit handling | #94, #157, #159 | #378, #385 | Approved, CI green (`backend/tests/maintenance/`) |
| **US-20** (Final hardening) | Reject past dates (`400 VALIDATION_ERROR`), same-user overlapping vehicle reservations (`409 RESERVATION_CONFLICT`), and overlapping joined rides | #161 | #372, #387 | `reservation` ~97–98% coverage on `develop` |
| **US-22** | Reservation cancellation (`POST /reservations/{id}/cancel`) with `cancelReason` exposed in responses | #161 | #337, #372 | `backend/tests/reservation/test_us22_cancel_reservation.py` |
| **US-24** (Final hardening) | Prevent overlapping driver+passenger / multi-trip conflicts on ride joins and expand edge-case tests | #162 | #387 | `carpool` 100% coverage on `develop` |
| **US-25** | Leave ride (`DELETE /reservations/{id}/passengers/{userId}`) | #162 | #338 | `backend/tests/carpool/test_us25_leave_ride.py` |
| **US-27** | Record vehicle return (`T-27.1`–`T-27.3`) | #163 | #366 | `backend/tests/test_handover_return.py` |
| **US-28** | Damage reports, pickup window, and mileage limit + frontend vehicle details/damage reports UI | #94, #130, #164 | #375, #385 | Approved, CI green |
| **US-30** | Fuel receipt history and consumption summary (`GET /vehicles/{id}/fuel-receipts`, `GET /vehicles/{id}/consumption`) | #165 | #383 | `backend/tests/fuel/test_fuel_history_api.py`, `backend/tests/fuel/test_fuel_domain.py`, `backend/tests/fuel/test_fuel_integration.py` |
| **US-31** | Fuel anomaly detection + cross-module `reservation_api.has_reservation_at` facade and 2-hour early pickup window | #165, #217 | #371, #383, #386 | `backend/tests/fuel/test_fuel_history_api.py`, `backend/tests/reservation/test_fuel_facade.py` |
| **US-32** | Non-fuel trip expenses API (`POST /expenses`, `GET /expenses`) and frontend recording/list screen | #82, #166 | #391, #393 | `backend/tests/fuel/test_us32_expenses.py`; Approved, CI green |
| **US-33 – US-37** | Fleet summary, cost, carbon, and utilization reports connected to real data + CSV exports (`Accept: text/csv`) | #167, #168 | #376 | `backend/tests/test_reporting.py`; Approved, CI green |
| **US-44** | Frontend fuel history with marked anomalies | #117, #172 | #373 | Approved, `frontend-ci.yml` green |
| **US-45** | Frontend fleet dashboard and cost, carbon, and utilization reports | #118, #172 | #370 | Approved, `frontend-ci.yml` green |
| **US-46, US-47** | One-command demo startup (`compose.demo.yml`), startup seed data, and PR checks | #104, #105, #173 | #388 | `compose-smoke.yml`, `test_demo_identity_seed.py`, `test_demo_location_seed.py`, `test_demo_fleet_seed.py` |
| **US-50** | Automated Playwright jury demo E2E steps 1–7 | #174, #228 | #384 | `e2e/playwright.config.ts`, `e2e.yml` |
| **US-51** | API flows on a real PostgreSQL database | #174 | #389 | `backend/tests/integration/`, `integration-tests.yml` |
| **US-52** | SonarQube technical debt publishing and release findings check | #106, #174 | #377 | `sonarqube.yml` |

## 2. Final Live Demo Scenario (Rehearsal Target: 2026-12-26)

1. [ ] **One-Command Stack Startup & Seed Verification (`US-46`, `US-47`):** Start the full stack with `docker compose` (`compose.demo.yml` / `docker-compose.yml`) and verify seeded users, locations, vehicles, and maintenance rules load cleanly.
2. [ ] **Auth, Password Reset & Driving Licence (`US-01` – `US-04`, `US-38`):** Log in as `FLEET_MANAGER`, demonstrate password reset (`PUT /api/v1/users/{userId}/password` / `#392` screen), confirm invalid licence inputs (out-of-range year or invalid symbols) are rejected (`400`), then register and verify a Class `D1` licence (`canDrive = true`; updated from `B` to `D1` in PR #367).
3. [ ] **Vehicle Status & Maintenance Rules (`US-08` – `US-12`, `US-39`):** Review vehicle cards and details, perform a manual status/detail update (`PATCH /vehicles/{id}` or `POST /vehicles/{id}/status`) in the UI. Optionally verify maintenance rules via API (`GET /maintenance/rules`; `PUT /maintenance/rules/{ruleId}` demonstrated via Swagger/API only if requested, as rule updates re-evaluate all vehicles).
4. [ ] **Recommendation, Conflict Guards & Cancellation (`US-18` – `US-22`, `US-40`):** Query recommendations for a destination, verify past-date (`400`) and overlapping reservation (`409`) guards, create a reservation (`allowRideSharing = true`), and cancel a reservation with `cancelReason` (`POST /reservations/{id}/cancel`).
5. [ ] **Carpool Match, Join & Leave (`US-23` – `US-25`, `US-41`):** Match rides via `GET /rides/matches`, join as a second staff user, verify overlapping driver+passenger conflict protection, and leave the ride (`DELETE /reservations/{id}/passengers/{userId}`).
6. [ ] **Pickup, Return, Damage Report & Maintenance Release (`US-13` – `US-17`, `US-26` – `US-28`, `US-42`, `US-43`):** Complete pickup/return checklists, log and view a damage report, inspect alerts/calendar/history, and record maintenance to return the vehicle to `AVAILABLE`.
7. [ ] **Fuel History, Anomalies & Expenses (`US-29` – `US-32`, `US-44`):** Record a fuel receipt (verifying the 2-hour early pickup compatibility via `has_reservation_at`), inspect consumption and anomalies on the fuel history screen, and add/list a non-fuel expense.
8. [ ] **Reports, CSV Export & Quality Gates (`US-33` – `US-37`, `US-45`, `US-48` – `US-52`):** Open summary, cost, carbon, and utilization dashboards, export CSV (`Accept: text/csv`), and confirm CI/CD workflows (`backend-tests.yml`, `compose-smoke.yml`, `frontend-ci.yml`, `openapi-lint.yml`, `integration-tests.yml`, `e2e.yml`, `sonarqube.yml`) and Playwright E2E steps pass.

## 3. Final Impediment, Scope & Risk Log

| ID | Description | Impact | Mitigation / Status |
|---|---|---|---|
| **IMP-03** | GitHub Codespaces storage quota filled before PR #382 could regenerate `frontend/src/api/schema.d.ts` via `npm run gen:api`. | Medium | Resolved `docs/openapi.yaml` indentation and updated `frontend/src/api/schema.d.ts` manually via GitHub web editor; all 4 CI checks passed and PR #382 merged into `develop`. Recommend cleaning unused Codespaces before future runs. |
| **IMP-04** | Default repository branch is `main`, so merging PRs into `develop` does not auto-close linked issues. | Low | Manually audited and closed completed issues (`#69`, `#86`–`#90`, `#153`–`#155`, `#315`, `#316`, `#380`, `#381`). |
| **SCOPE-01** | `US-06` (`#91`, `1 SP`, `Could` — Update driver profile) deferred out of Final delivery scope. | Low | Documented as deferred in `#91` and `docs/srs/traceability_matrix.md`; OpenAPI contract (`PUT /drivers/{id}`) remains intact. |
| **DOC-01** | Exact test filenames inside `backend/tests/maintenance/` and `backend/tests/vehicle/` were not listed in the web search slice (40-file UI cap) when compiling the matrix on 2026-12-25. | Low | Verified directory-level and PR CI status (`PR #378`, `PR #385`); can optionally be refined to individual filenames after final local clone or demo rehearsal. |
