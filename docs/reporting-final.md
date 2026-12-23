# FleetSync reporting · US-33 to US-37

Use a fleet manager token and the same inclusive Istanbul dates on all four pages.
Example for a backend exposed on port 8000

```sh
base=http://localhost:8000/api/v1/reports
period='from=2026-12-01&to=2026-12-31'
for report in summary cost carbon utilization; do
  curl -fsS -H "Authorization: Bearer $TOKEN" "$base/$report?$period"
done
curl -fsS -H "Authorization: Bearer $TOKEN" -H 'Accept: text/csv' \
  "$base/cost?$period&vehicleId=$VEHICLE_ID" -o cost.csv
```

Cost, carbon and utilization support the optional vehicleId filter and CSV.
Summary always returns JSON. Invalid periods return 400, missing credentials 401
and non-manager roles 403.

## Calculation choices for review

- Fleet status and open alerts are current snapshots. Active reservations are ACTIVE bookings overlapping the requested period.
- Fuel receipts and expenses use their local transaction dates. Maintenance uses the service date.
  A completed trip contributes its return odometer minus the pickup reading on the return date.
  Per-km ratios are null when no distance was measured.
- Shared rides count completed trips starting in the period with at least one joined passenger.
  Each joined passenger is assumed to avoid one separate trip of the estimated distance.
  Estimated savings use that vehicle's measured period emissions per km. Trips without measured
  distance still contribute saved km but no estimated avoided emissions. This estimate is not
  deducted from actual vehicle emissions.
- Utilization counts the union of non-cancelled bookings during weekdays 08:00–17:00,
  after vehicle creation and outside maintenance and out-of-service windows.
  Fleet utilization divides combined hours by combined capacity. Zero capacity gives 0%.
- The reservation facade now provides list_reservations_in_period(session, start_at, end_at)
  with an exclusive upper bound. Results include partial overlaps and count only ride passengers.

## Reproduction

Run `cd backend && uv run pytest -o addopts='' tests/test_reporting.py tests/test_architecture.py`
and `uv run lint-imports`. For the browser check, select the same period on all four screens,
compare filtered JSON items against each CSV download, and confirm a staff token is denied.
