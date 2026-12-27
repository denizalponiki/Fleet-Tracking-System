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

## One-command demo startup

Use a separate Compose project and a fresh database volume for the jury demo.
Configure the root .env as described in docs/docker-compose.md and add a unique
DEMO_SEED_PASSWORD (at least eight characters). Keep it out of version control.
Stop any stack using ports 8080 or 8000 first.

```sh
docker compose -p fleetsync-demo -f docker-compose.yml -f compose.demo.yml up --build -d --wait
```

Open http://localhost:8080/login and sign in as manager@fleetsync.example,
driver@fleetsync.example, passenger@fleetsync.example or maintenance@fleetsync.example.
The override migrates and seeds before the API starts. A failed seed stops startup.
The ordinary docker-compose.yml does not load demo users. Existing demo passwords
are preserved on restart. Stop the demo with `docker compose -p fleetsync-demo down`.
