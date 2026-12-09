# Demo identity and destination data

This increment of #104 seeds four fictional accounts (driver, passenger,
manager and maintenance) at `@fleetsync.example` and a verified D1 licence, plus the three canonical destinations exposed by #323.
Run only against a dedicated demo database with the identity schema initialized.

From backend/, set DATABASE_URL, JWT_SECRET and a local DEMO_SEED_PASSWORD,
run `uv run alembic upgrade head`, then `uv run python -m scripts.seed_demo_identity`. All four accounts use
the supplied password on first creation. Rerunning leaves existing demo
records and passwords intact. The script does not create tables.

Destinations are loaded from the reservation public API catalog, with stable UUIDs ending c042 (Konya, 200 km), c043 (Eskisehir, 230 km), and c044 (Istanbul, 450 km). Repeated runs preserve matching rows; conflicting existing data aborts the transaction.

Startup wiring, vehicles and maintenance state remain part
of #104. Follow sprint2_seed_data_design.md once the corresponding schemas
and application behavior are available.
