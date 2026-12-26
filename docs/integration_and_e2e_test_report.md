# Integration and E2E Test Report · US-50, US-51

This report shows the results of the end-to-end test of the jury demo (US-50) and the PostgreSQL integration tests (US-51), with a coverage summary.
It was taken on `develop` at `9d6d55e` (25 December 2026), with the clock fix of #395 applied.
The test cases are listed in [test_plans_and_coverage.md](test_plans_and_coverage.md): §6.14 for the E2E cases and §6.6 for the fuel cases.

## 1. Summary

| Level | Tool | Tests | Result on `develop` | CI workflow | Latest run |
|---|---|---|---|---|---|
| End to end (US-50) | Playwright 1.63, Chromium, full Docker Compose stack | 1 journey, 7 named steps | Passed (7.3 s) | `e2e.yml` | [51741799933](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/51741799933) |
| Integration (US-51) | pytest on PostgreSQL 16 | 7 | 7 passed | `integration-tests.yml` | [51740420291](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/51740420291) |
| Backend unit and API | pytest, pytest-cov | 649 (+15 integration, skipped without PostgreSQL) | 649 passed, coverage 98 % | `backend-tests.yml` | [51741799842](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/51741799842) |
| Frontend | Vitest, Testing Library | 174 | 174 passed, coverage 98.1 % | `frontend-ci.yml` | [51741799824](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/51741799824) |

The CI history is clean:

- **Integration:** all of the latest 14 runs passed.
- **E2E:** 12 of the latest 13 runs passed. The failed run was expected; see §2.3.

## 2. End-to-end test of the jury demo (US-50)

### 2.1 What it covers

`e2e/tests/jury-demo.spec.ts` follows the jury demo in `system_vision.md` §11 through the real user interface.
It uses the demo seed on the Konya campus.
Each demo step is a named `test.step`, so a failure report names the step that broke (AC2).

| Step | What the test checks | Test case |
|---|---|---|
| 1 | A staff member requests a vehicle for a trip | TC-E2E-01 |
| 2 | The vehicle whose service is close is blocked with a reason, and a suitable one is recommended | TC-E2E-01 |
| 3 | A colleague travelling to the same destination joins the ride | TC-E2E-02 |
| 4 | The driver picks up the vehicle with the checklist | TC-E2E-03 |
| 5 | On return the service falls due, the vehicle goes to maintenance, and the officer is notified | TC-E2E-03, TC-E2E-04 |
| 6 | The maintenance officer records the service, and the vehicle is available again | TC-E2E-04 |
| 7 | The fleet manager sees cost, carbon and utilisation for the period | TC-E2E-05 |

### 2.2 How it runs in CI

`e2e.yml` runs on every pull request and every push to `develop` and `main`. Each run does the following:

1. Builds and starts the whole stack with `docker compose up` (database, backend and frontend).
2. Loads the demo seed.
3. Runs the test in Chromium with the time zone set to UTC.
4. Uploads the Playwright report and traces as an artifact.
5. Removes the stack and its volume, so every run starts from a fresh database.

Timings of the latest run on `develop` (1 min 29 s in total):

| Phase | Duration |
|---|---|
| Build and start the stack | 51 s |
| Load the demo seed | 2 s |
| Install Playwright | 16 s |
| Run the jury demo (7 steps) | 8 s (test: 6.4 s) |
| Upload the report, remove the stack | 7 s |

### 2.3 A failure names the broken step (AC2)

Run [51422042029](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/51422042029) on 23 December ran Steps 1 to 6 successfully.
It failed at Step 7, because the reporting backend (#376) was not merged yet:

```
✘ jury demo: steps 1-7 of system_vision.md §11
  › Step 7 · The fleet manager sees cost, carbon and utilisation for the period (TC-E2E-05)
  Error: expect(locator).toBeVisible() failed
```

The report also included screenshots and a trace. After #376 was merged, the same test passed all 7 steps.

### 2.4 Running it locally

```bash
docker compose down -v
docker compose up --build -d --wait
docker compose exec -T -e PYTHONPATH=/app -e DEMO_SEED_PASSWORD=demo-pass-1234 \
  backend python scripts/seed_demo_identity.py
cd e2e && npm ci && npx playwright install chromium
E2E_PASSWORD=demo-pass-1234 npx playwright test
npx playwright show-report        # opens the HTML report after a run
```

The journey changes the data: it books the vehicle and records a return and a service. This is why the first command recreates the database before each run. More options are in [e2e/README.md](../e2e/README.md).

## 3. PostgreSQL integration tests (US-51)

### 3.1 Environment

- **Database:** each run uses a fresh PostgreSQL 16 database. Its name must end with `_test`, so a real database cannot be wiped by mistake.
- **Setup:** the schema is built from zero with the Alembic migrations, then the demo seed is loaded.
- **API calls:** the tests call the real FastAPI application through HTTP, with real JWT logins.
- **CI:** `integration-tests.yml` runs them with a `postgres:16` service container (`pytest -m integration`) on pull requests and pushes to `develop` and `main` that change `backend/`. The latest run took 42 s.
- **Without PostgreSQL:** when `TEST_DATABASE_URL` is not set, the tests are skipped. This is why the backend job reports 15 skipped tests.

### 3.2 Test cases

| Test | Flow checked on PostgreSQL | Story | Task |
|---|---|---|---|
| `test_overlapping_reservation_of_the_same_vehicle_is_rejected` | A second, overlapping reservation of the same vehicle gets `409` | US-20, US-21 | #231 |
| `test_a_reservation_after_the_first_one_ends_is_accepted` | A reservation right after the first one ends is accepted | US-20, US-21 | #231 |
| `test_return_past_the_oil_change_limit_raises_the_alert_and_blocks_the_vehicle` | A return past the service limit raises a `DUE` alert and sends the vehicle to maintenance | US-13, US-27 | #232 |
| `test_return_under_the_limit_leaves_the_vehicle_available` | A return under the limit leaves the vehicle available | US-13, US-27 | #232 |
| `test_receipt_is_stored_with_its_unit_price_and_updates_the_consumption` | A fuel receipt is stored with its unit price and updates the consumption | US-29, US-30 | #233 |
| `test_rejected_receipts_leave_nothing_in_the_database` | A rejected receipt (over the tank capacity, or mileage too low) leaves nothing in the database | US-29 | #233 |
| `test_a_spike_too_large_for_the_columns_is_saved_at_the_ceiling` | A spike of 960 L/100 km (+11,900 %) is saved at the `numeric(6,2)` ceiling of 9,999.99 instead of failing (TC-FUEL-19) | US-31 | #233 |

### 3.3 Running them locally

```bash
cd backend
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost/fleet_test uv run pytest -m integration --no-cov -v
```

## 4. Coverage summary

The quality gate is 50 % (US-49). Both the backend and the frontend are far above it.

### 4.1 Backend

The backend has 3,654 statements. In the same setup as CI (without PostgreSQL), coverage is **98 %**. With the integration tests included, it is **99 %**.

Coverage by module, with integration tests included:

| Module | Statements | Coverage |
|---|---|---|
| carpool | 104 | 100 % |
| fuel | 504 | 100 % |
| handover | 495 | 100 % |
| maintenance | 625 | 100 % |
| vehicle | 360 | 100 % |
| reporting | 180 | 98 % |
| reservation | 707 | 97 % |
| identity | 482 | 96 % |
| shared | 154 | 95 % |

The import-linter contracts of ADR-002 are kept: 2 kept, 0 broken.

### 4.2 Frontend

21 test files, 174 tests, all passed.

| Statements | Branches | Functions | Lines |
|---|---|---|---|
| 98.1 % | 91.41 % | 93.95 % | 98.1 % |

## 5. Clock stability

The final submission runs late at night, so the suite was also run with the clock moved forward (`time-machine`, on PostgreSQL 16).

- **Found:** `test_a_spike_too_large_for_the_columns_is_saved_at_the_ceiling` failed every night between 22:00 and 24:00 Istanbul time.
  - The test books a trip that starts 2 hours from now, so after 22:00 its receipts fall on the next Istanbul date.
  - `GET /fuel/anomalies` without `from`/`to` lists receipts only up to today, so the new receipt was left out.
- **Fixed in #395:** the test now asks for the receipt's own day. The API behaviour is unchanged.
- **After the fix:** the 7 integration tests passed at 12:30, 21:59, 22:00, 22:30, 23:45, 23:59, 00:00, 01:30 and 05:00. In UTC, as in CI, the full backend suite passed 664 of 664 tests at 22:30, 23:59 and 00:30 Istanbul time.
- **Maintenance tests:** the midnight problems in `test_us15_records.py` and `test_us16_calendar.py` are handled separately in #394.

## 6. Known limitations

- **One E2E journey:** the E2E test covers the jury demo's happy path in Chromium only. Error cases are covered by the API and frontend tests.
- **Identity test on local machines:** `test_us03_ac3_past_expiry_date_returns_400_validation_error` can fail on a computer set to Istanbul time between 00:00 and 03:00. The test takes today's date from the local time zone, while the backend uses UTC. CI runs in UTC, so CI is not affected.
- **Slow machines:** on a 2-core machine, a full parallel Vitest run with coverage can hit test timeouts. `npx vitest run --maxWorkers=1` passes all 174 tests. CI is not affected.
