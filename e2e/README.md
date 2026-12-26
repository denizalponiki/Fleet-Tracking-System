# E2E · Jury demo (US-50)

One Playwright test, `tests/jury-demo.spec.ts`, runs the jury demo of
[`docs/system_vision.md` §11](../docs/system_vision.md) in the browser, as four users:

| Step | What is checked | Test case |
|---|---|---|
| 1 | The driver requests a vehicle for a trip to Konya (7 seats, 400 km) | TC-E2E-01 |
| 2 | 06 FS 101 is blocked with its maintenance reason, 06 FS 102 is recommended and reserved | TC-E2E-01 |
| 3 | The passenger finds the ride and joins it | TC-E2E-02 |
| 4 | The driver picks up 06 FS 102 with the checklist | TC-E2E-03 |
| 5 | The return at 60,020 km raises the oil-change alert, the vehicle goes to maintenance and the officer sees the alert | TC-E2E-03, TC-E2E-04 |
| 6 | The maintenance officer records the service; the alert is resolved and the vehicle is available again | TC-E2E-04 |
| 7 | The fleet manager's dashboard shows cost, carbon and utilisation | TC-E2E-05 |

Each step is a `test.step`, so a failing run names the step that broke (US-50 AC2).
Traces and screenshots are kept for a failed run (`test-results/`), and the HTML report is in `playwright-report/`.

## Run it locally

The test needs the Compose stack with the demo seed. It uses up the seed (it books the trip and records
the service), so start from an empty database each time:

```bash
docker compose down -v
docker compose up --build -d --wait
docker compose exec -T -e PYTHONPATH=/app -e DEMO_SEED_PASSWORD=demo-pass-1234 \
  backend python scripts/seed_demo_identity.py

cd e2e
npm ci
npx playwright install chromium
E2E_PASSWORD=demo-pass-1234 npx playwright test
npx playwright show-report        # after a run, opens the HTML report
```

| Variable | Default | Meaning |
|---|---|---|
| `E2E_PASSWORD` | — (required) | The `DEMO_SEED_PASSWORD` the seed was run with |
| `E2E_BASE_URL` | `http://127.0.0.1:8080` | The frontend; use `http://localhost:5173` for the Vite dev server |

The trip starts at the next full hour plus one hour, because the pickup checklist opens 2 hours before
the start (#375) and a start cannot be in the past.

## In CI

`.github/workflows/e2e.yml` builds the stack, loads the seed, runs the test and uploads
`e2e-playwright-report` (report and traces) as an artifact, also when a step fails.
