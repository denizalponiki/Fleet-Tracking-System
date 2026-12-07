# Demo identity data

This increment of #104 seeds four fictional accounts (driver, passenger,
manager and maintenance) at `@fleetsync.example` and a verified D1 licence.
Run only against a dedicated demo database with the identity schema initialized.

From backend/, set DATABASE_URL, JWT_SECRET and a local DEMO_SEED_PASSWORD,
then run `uv run python -m scripts.seed_demo_identity`. All four accounts use
the supplied password on first creation. Rerunning leaves existing demo
records and passwords intact. The script does not create tables.

Startup wiring, destination data, vehicles and maintenance state remain part
of #104. Follow sprint2_seed_data_design.md once the corresponding schemas
and application behavior are available.
