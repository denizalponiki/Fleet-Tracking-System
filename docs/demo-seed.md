# Demo identity, destination and fleet data

This increment of #104 seeds four fictional accounts (driver, passenger,
manager and maintenance) at `@fleetsync.example` and a verified D1 licence, plus the three canonical destinations exposed by #323.
Run only against a dedicated demo database with the identity schema initialized.

From backend/, set DATABASE_URL, JWT_SECRET and a local DEMO_SEED_PASSWORD,
run `uv run alembic upgrade head`, then `uv run python -m scripts.seed_demo_identity`. All four accounts use
the supplied password on first creation. Rerunning leaves existing demo
records and passwords intact. The script does not create tables.

Destinations are loaded from the reservation public API catalog, with stable UUIDs ending c042 (Konya, 200 km), c043 (Eskisehir, 230 km), and c044 (Istanbul, 450 km). Repeated runs preserve matching rows; conflicting existing data aborts the transaction.

Three canonical vehicles are seeded: 06 FS 101 (39,900 km, 100 km to oil service), 06 FS 102 (59,450 km, 550 km to oil service), and 06 FS 103 (12,300 km, five seats). IDs match OpenAPI. The migration supplies maintenance rules; the seed creates one plan per active rule for new vehicles. Service dates use the current Istanbul date, other rules start at current mileage, and fuel/tank choices not fixed by the contract are synthetic. Existing vehicles are not reset on rerun. Use a fresh dedicated database to replay the initial demo. Reservations and subsequent maintenance outcomes are created during the demo, not preloaded.

Docker startup wiring remains separate in #340; seed execution is explicit and requires DEMO_SEED_PASSWORD.
