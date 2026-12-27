# Fleet Tracking System (FTS) · Requirements Traceability Matrix

| | |
|---|---|
| **Owner** | Ahmet Can Vurmaz (Product Owner & Requirements Engineer) |
| **Version** | 2.0 · Final / Sprint 4 (2026-12-25) |
| **Sources** | `docs/product_backlog.md`, `docs/openapi.yaml` (v1.1.0), `docs/test_plans_and_coverage.md`, `docs/sprint-reports/final_demo_and_po_log.md` |

| Story ID | Priority | Target | SRS Req | OpenAPI Endpoint(s) | Test Case ID(s) | Issue / PR |
|---|---|---|---|---|---|---|
| **US-01** | Must | Sprint 3 | REQ-ID-01 | `POST /auth/login`, `GET /me` | TC-AUTH-01, TC-AUTH-02, TC-AUTH-03, `backend/tests/test_identity_us01.py` | #153 (F1.1), #311 (PR #317) |
| **US-02** | Must | Sprint 3 | REQ-ID-02 | `GET /users`, `POST /users`, `PUT /users/{userId}/password` | TC-AUTH-04, `backend/tests/test_identity_us02.py` | #153 (F1.1), #312 (PR #318), #380 (PR #382, PR #392) |
| **US-03** | Must | Sprint 3 | REQ-ID-03 | `POST /drivers/{id}/licenses`, `GET /drivers/{id}/licenses`, `GET /drivers/{id}` | TC-LIC-01 – TC-LIC-12, `backend/tests/test_identity_us03.py` | #154 (F1.2), #313 (PR #319), #381 (PR #382) |
| **US-04** | Must | Sprint 3 | REQ-ID-04 | `POST /drivers/{id}/licenses/{licenseId}/verify` | TC-ELG-05, `backend/tests/test_identity_us04.py` | #154 (F1.2), #314 (PR #320) |
| **US-05** | Must | Sprint 3 | REQ-ID-05 | `GET /drivers/{id}/eligibility` | TC-ELG-01 – TC-ELG-04, `backend/tests/test_identity_us05.py` | #155 (F1.3), #315 (PR #321) |
| **US-06** | Could | Final | REQ-ID-06 | `PUT /drivers/{id}` | *Deferred (out of scope for Final)* | #153 (F1.1), #91 (Deferred) |
| **US-07** | Must | Sprint 3 | REQ-VEH-01 | `POST /vehicles` | TC-VEH-01 – TC-VEH-08 | #156 (F2.1) |
| **US-08** | Must | Sprint 3 | REQ-VEH-02 | `GET /vehicles`, `GET /vehicles/{id}` | TC-VEH-09 – TC-VEH-15 | #156 (F2.1) |
| **US-09** | Should | Final | REQ-VEH-03 | `PATCH /vehicles/{id}`, `POST /vehicles/{id}/status` | TC-MNT-10 | #156 (F2.1), PR #378, #94 (PR #385) |
| **US-10** | Should | Final | REQ-MNT-01 | `GET /maintenance/rules`, `PUT /maintenance/rules/{ruleId}` | `backend/tests/maintenance/` (PR #378 CI) | #157 (F3.1), PR #378 |
| **US-11** | Must | Sprint 3 | REQ-MNT-01 | `GET /vehicles/{id}/maintenance-status` | TC-MNT-01 – TC-MNT-04 | #157 (F3.1) |
| **US-12** | Must | Sprint 3 | REQ-MNT-02 | `GET /vehicles/recommendations` | TC-REC-01 – TC-REC-03, TC-E2E-01 | #157 (F3.1) |
| **US-13** | Must | Sprint 3 | REQ-MNT-03 | `POST /reservations/{id}/return` | TC-MNT-05 – TC-MNT-07, TC-E2E-03 | #158 (F3.2) |
| **US-14** | Must | Sprint 3 | REQ-MNT-03 | `GET /maintenance/alerts` | TC-ALR-01 – TC-ALR-06, TC-E2E-04 | #158 (F3.2) |
| **US-15** | Must | Sprint 3 | REQ-MNT-03 | `POST /maintenance/records` | TC-MNT-08, TC-MNT-09, TC-E2E-04 | #158 (F3.2) |
| **US-16** | Should | Final | REQ-MNT-03 | `GET /maintenance/calendar` | `backend/tests/maintenance/` (PR #378 CI) | #159 (F3.3), PR #378 |
| **US-17** | Could | Final | REQ-MNT-03 | `GET /vehicles/{id}/maintenance-records` | `backend/tests/maintenance/` (PR #378, PR #385 CI) | #159 (F3.3), PR #378, #94 (PR #385) |
| **US-18** | Must | Sprint 3 | REQ-RES-01 | `GET /locations` | TC-LOC-01 – TC-LOC-03, TC-E2E-01 | #160 (F4.1) |
| **US-19** | Must | Sprint 3 | REQ-RES-01 | `GET /vehicles/recommendations` | TC-REC-04 – TC-REC-06, TC-E2E-01 | #160 (F4.1) |
| **US-20** | Must | Sprint 3 | REQ-RES-02 | `POST /reservations` | TC-RES-01 – TC-RES-05, TC-RES-08 – TC-RES-10, TC-E2E-01 | #161 (F4.2), PR #372, PR #387 |
| **US-21** | Must | Sprint 3 | REQ-RES-02 | `GET /reservations`, `GET /reservations/{id}` | TC-RES-07 | #161 (F4.2) |
| **US-22** | Should | Final | REQ-RES-02 | `POST /reservations/{id}/cancel` | TC-RES-06, `backend/tests/reservation/test_us22_cancel_reservation.py` | #161 (F4.2), PR #337, PR #372 |
| **US-23** | Must | Sprint 3 | REQ-CRP-01 | `GET /rides/matches` | TC-POOL-01 – TC-POOL-03, `backend/tests/carpool/test_us23_find_rides.py` | #162 (F5.1) |
| **US-24** | Must | Sprint 3 | REQ-CRP-02 | `POST /reservations/{id}/passengers` | TC-POOL-04 – TC-POOL-06, TC-E2E-02, `backend/tests/carpool/test_us24_join_ride.py` | #162 (F5.1), PR #387 |
| **US-25** | Could | Final | REQ-CRP-02 | `DELETE /reservations/{id}/passengers/{userId}` | `backend/tests/carpool/test_us25_leave_ride.py` | #162 (F5.1), PR #338 |
| **US-26** | Must | Sprint 3 | REQ-HND-01 | `GET /checklist-templates`, `POST /reservations/{id}/pickup` | TC-HND-01, TC-HND-02, TC-E2E-03, `backend/tests/test_handover_pickup.py` | #163 (F6.1) |
| **US-27** | Must | Sprint 3 | REQ-HND-02 | `POST /reservations/{id}/return` | TC-HND-03 – TC-HND-06, TC-E2E-03, `backend/tests/test_handover_return.py` | #163 (F6.1), PR #366 |
| **US-28** | Should | Final | REQ-HND-03 | `POST /damage-reports`, `GET /vehicles/{id}/damage-reports` | Handover / UI CI (PR #375, PR #385) | #164 (F6.2), #130 (PR #375), #94 (PR #385) |
| **US-29** | Must | Sprint 3 | REQ-FUE-01 | `POST /fuel-receipts` | TC-FUEL-01 – TC-FUEL-04, `backend/tests/fuel/test_fuel_receipts_api.py`, `backend/tests/fuel/test_fuel_domain.py`, `backend/tests/fuel/test_fuel_integration.py` | #165 (F7.1) |
| **US-30** | Should | Final | REQ-FUE-01 | `GET /vehicles/{id}/fuel-receipts`, `GET /vehicles/{id}/consumption` | TC-FUEL-05, `backend/tests/fuel/test_fuel_history_api.py`, `backend/tests/fuel/test_fuel_domain.py`, `backend/tests/fuel/test_fuel_integration.py` | #165 (F7.1), PR #383 |
| **US-31** | Should | Final | REQ-FUE-02 | `POST /fuel-receipts`, `GET /fuel/anomalies` | TC-FUEL-06 – TC-FUEL-09, `backend/tests/fuel/test_fuel_history_api.py`, `backend/tests/fuel/test_fuel_integration.py`, `backend/tests/reservation/test_fuel_facade.py` | #165 (F7.1), #217 (PR #371), PR #383, PR #386 |
| **US-32** | Could | Final | REQ-FUE-03 | `POST /expenses`, `GET /expenses` | `backend/tests/fuel/test_us32_expenses.py` | #166 (F7.2), #82 (PR #391, PR #393) |
| **US-33** | Should | Final | REQ-REP-01 | `GET /reports/summary` | `backend/tests/test_reporting.py` | #167 (F8.1), PR #376 |
| **US-34** | Must | Final | REQ-REP-01 | `GET /reports/cost` | TC-E2E-05, `backend/tests/test_reporting.py` | #167 (F8.1), PR #376 |
| **US-35** | Must | Final | REQ-REP-02 | `GET /reports/carbon` | TC-E2E-05, `backend/tests/test_reporting.py` | #168 (F8.2), PR #376 |
| **US-36** | Must | Final | REQ-REP-03 | `GET /reports/utilization` | TC-E2E-05, `backend/tests/test_reporting.py` | #167 (F8.1), PR #376 |
| **US-37** | Could | Final | REQ-REP-04 | `GET /reports/cost`, `GET /reports/carbon`, `GET /reports/utilization` (`Accept: text/csv`) | `backend/tests/test_reporting.py` | #167 (F8.1), PR #376 |
| **US-38** | Must | Sprint 3 | UI (§4) | `POST /auth/login`, `GET /me` | TC-E2E-01 – TC-E2E-05 | #169 (F9.1) |
| **US-39** | Must | Sprint 3 | UI (§4) | `GET /vehicles` | TC-E2E-01 – TC-E2E-05 | #169 (F9.1) |
| **US-40** | Must | Sprint 3 | UI (§4) | `GET /vehicles/recommendations`, `POST /reservations` | TC-E2E-01 | #170 (F9.2) |
| **US-41** | Must | Sprint 3 | UI (§4) | `GET /rides/matches`, `POST /reservations/{id}/passengers` | TC-E2E-02 | #170 (F9.2) |
| **US-42** | Must | Sprint 3 | UI (§4) | `GET /checklist-templates`, `POST .../pickup`, `POST .../return` | TC-E2E-03 | #171 (F9.3) |
| **US-43** | Must | Sprint 3 | UI (§4) | `GET /maintenance/alerts`, `GET /maintenance/calendar`, `POST /maintenance/records` | TC-E2E-04 | #171 (F9.3) |
| **US-44** | Should | Final | UI (§4) | `POST /fuel-receipts`, `GET /vehicles/{id}/fuel-receipts` | `frontend-ci.yml` (`frontend/src/pages/fuel.ts`) | #172 (F9.4), #117 (PR #373) |
| **US-45** | Should | Final | UI (§4) | `GET /reports/*` | TC-E2E-05, `frontend-ci.yml` (`frontend/src/pages/reports.ts`) | #172 (F9.4), #118 (PR #370) |
| **US-46** | Must | Sprint 3 | NFR (§5) | — (Docker Compose) | CI Pipeline (`compose-smoke.yml`, `compose.demo.yml`, `docker-compose.yml`) | #173 (F10.1), #104, #105 (PR #388) |
| **US-47** | Must | Sprint 3 | NFR (§5) | — (Seed Data) | CI Pipeline / TC-E2E-01, `backend/tests/test_demo_identity_seed.py`, `backend/tests/test_demo_location_seed.py`, `backend/tests/test_demo_fleet_seed.py` | #173 (F10.1), #104, #105 (PR #388) |
| **US-48** | Must | Sprint 3 | NFR (§5) | — (GitHub Actions CI) | CI Pipeline (`backend-tests.yml`, `compose-smoke.yml`, `frontend-ci.yml`, `openapi-lint.yml`, `integration-tests.yml`, `e2e.yml`, `sonarqube.yml`) | #173 (F10.1) |
| **US-49** | Must | Sprint 3 | NFR (§5) | — (pytest-cov ≥ 50%) | CI Pipeline (`backend-tests.yml`) | #174 (F10.2), #224, #225 |
| **US-50** | Must | Final | NFR (§5) | — (Playwright E2E) | TC-E2E-01 – TC-E2E-05, `e2e/playwright.config.ts`, `e2e.yml` | #174 (F10.2), #228 (PR #384) |
| **US-51** | Must | Final | NFR (§5) | — (PostgreSQL Integration) | CI Pipeline (`integration-tests.yml`, `backend/tests/integration/`) | #174 (F10.2), PR #389 |
| **US-52** | Should | Final | NFR (§5) | — (SonarQube) | CI Pipeline (`sonarqube.yml`) | #174 (F10.2), #106 (PR #377) |
