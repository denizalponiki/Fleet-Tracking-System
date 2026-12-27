# Fleet Tracking System (FTS) backend

Python 3.12 · FastAPI · SQLAlchemy 2.x · PostgreSQL 16. Architecture: [ADR-001](../docs/adr/ADR-001-python-fastapi.md), [ADR-002](../docs/adr/ADR-002-modular-monolith.md), [C4 Level 3](../docs/c4/README.md#3-level-3--components-of-the-backend-api).

## Layout

```text
backend/
├── pyproject.toml          # dependencies, pytest/coverage (>= 50%), ruff, import-linter contracts
├── app/
│   ├── main.py             # create_app(): mounts every module router under /api/v1, GET /api/v1/health
│   ├── shared/             # config, db (unit of work), problems (RFC 9457), security (JWT, roles), events
│   └── modules/
│       └── <module>/       # identity, vehicle, maintenance, reservation, carpool, handover, fuel, reporting
│           ├── api.py          # public facade: the ONLY file other modules may import
│           ├── router.py       # FastAPI routes = operations of this module's OpenAPI tags
│           ├── schemas.py      # Pydantic models matching docs/openapi.yaml
│           ├── service.py      # use cases (no commit; the request commits once)
│           ├── domain.py       # rules; raise DomainError(status, code, detail)
│           ├── repository.py   # queries on this module's tables
│           ├── models.py       # ORM tables (docs/uml/er_diagram.md), private
│           └── events.py       # events published / handlers subscribed
├── alembic.ini
├── migrations/             # Alembic migrations, the only way the schema changes
└── tests/
```

## Run locally

Requires [uv](https://docs.astral.sh/uv/). From `backend/`:

```bash
uv sync
```

```bash
uv run pytest
```

```bash
uv run lint-imports
```

```bash
uv run uvicorn app.main:app --reload --port 8000
```

`JWT_SECRET` must be set (in `.env` or the environment); `DATABASE_URL` defaults to the local `db` settings from `.env.example`.

## Tests and coverage

`uv run pytest` runs every test with coverage (pytest-cov) and prints a per-file table with the missed lines. The run fails if total coverage is below 50% (`fail_under` in `pyproject.toml`). Coverage measures `app/` only: tests and `migrations/` are outside it, and `app/shared/config.py` is omitted.

```bash
uv run pytest                      # all tests with the coverage table
uv run pytest tests/fuel -v        # one module's tests
uv run pytest --cov-report=html    # browsable report in htmlcov/index.html
```

CI runs the same command on every pull request and on every push to `develop` and `main` (`.github/workflows/backend-tests.yml`). The coverage table is in the run's job summary and `coverage.xml` is uploaded as an artifact.

## Database migrations

The schema is changed only through Alembic migrations in `migrations/versions/`, written by hand from [er_diagram.md](../docs/uml/er_diagram.md). Autogenerate is off on purpose (see `migrations/env.py`). `DATABASE_URL` and `JWT_SECRET` must be set.

```bash
uv run alembic upgrade head
```

To change the schema, agree on it with the Lead Architect, update `er_diagram.md` and add a migration in the same PR. Never edit a migration that is already on `develop`.

```bash
uv run alembic revision --rev-id 0002 -m "add vehicle colour"
```

The PostgreSQL tests in `tests/test_migrations.py` are skipped unless `TEST_DATABASE_URL` points to a disposable database whose name ends with `_test`. They delete everything in it.

## Rules for module owners

1. Work only inside your module folder; add one route per operation of your OpenAPI tag, with the same `operationId`.
2. Need another module? Call its `api.py`. If the function you need is missing, ask its owner to add it there.
3. Need to react to another module? Subscribe to its event in your `events.py` (example: `maintenance` handles `TripCompleted` from `handover`).
4. Errors: `raise DomainError(409, "RESERVATION_CONFLICT", "...")` with a code from `ErrorCode` in `openapi.yaml`.
5. Roles: `Depends(require_role(Role.FLEET_MANAGER))` or `Depends(current_user)`.

`uv run pytest` fails if a module imports another module's internals; `uv run lint-imports` fails if a dependency goes the wrong way.
