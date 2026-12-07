# Docker Compose development setup

Refs #103. This first increment runs PostgreSQL 16 and the Python 3.12 backend.
It uses the existing uv.lock and /api/v1/health endpoint.

## Start

1. Copy .env.example to .env in the repository root.
2. Set JWT_SECRET to a random secret, for example from
   `python -c "import secrets; print(secrets.token_hex(32))"`.
3. Set PostgreSQL credentials and the matching DATABASE_URL. Inside Compose the
   hostname must be db, not localhost. URL-encode any special characters in
   the URL credentials. Do not commit .env.
4. Run `docker compose config --quiet`.
5. Run `docker compose up --build -d --wait`.
6. Open http://localhost:8000/api/v1/health and
   http://localhost:8000/api/v1/docs.

The API is bound to localhost on the host machine. PostgreSQL is reachable only
inside the Compose network. The API starts after PostgreSQL reports ready and
runs as a non-root user. Runtime dependencies come from the committed lockfile;
development dependencies and local secrets are excluded from the image.

## Scope and dependencies

- A healthy API confirms database connectivity, **not schema or demo readiness**.
- develop currently has no Alembic migration environment or revisions.
  This setup does not create tables automatically. Schema initialization must be
  coordinated with the database/module owners before testing database-backed login.
- Frontend PR #310 is still pending. Its React/Vite client uses /api/v1 on the
  same origin. The frontend container and reverse proxy must preserve that prefix
  when this integration is added; the mock server is not the demo backend.
- Demo seed data belongs to #104 and follows sprint2_seed_data_design.md.
- Existing backend tests and the coverage gate from #331 remain unchanged.
- Full #103 acceptance requires all three services and a verified login page.
  This backend/database increment alone does not complete #103.

## Stop and troubleshooting

`docker compose down` stops services while preserving the named database volume.
Existing PostgreSQL volumes retain their original credentials; changing .env does
not change the database role password. Do not delete the volume to fix credentials
unless you intentionally want to discard its data.

Use `docker compose ps` and `docker compose logs backend db` to inspect startup.
A missing JWT_SECRET or DATABASE_URL fails configuration early.
A 503 health response indicates that the backend cannot query the database.

## Frontend integration preview

The optional compose.frontend.yml overlay adds the frontend production build and
Nginx reverse proxy. It requires the frontend source from #310 to be present.
After that PR is integrated, run:

```bash
docker compose -f docker-compose.yml -f compose.frontend.yml up --build -d --wait
```

Open http://localhost:8080/login. Nginx preserves /api/v1 when forwarding to
backend:8000 and serves index.html for browser routes. This checks delivery of the
login page; successful sign-in still requires application tables and demo accounts.

Until #310 is merged, CI checks out its immutable commit
2b8843077295cf517db92159f2dbb72503832bce as a temporary build fixture. It uses
frontend source already present on the working branch in preference to that fixture.
No frontend application code is copied into this PR's commit history. Remove the
fixture checkout when #310 is integrated. The default Compose command remains
backend/database only until the frontend dependency is merged and enabled by default.

## Validation scope

Build the image, start the services, verify the health response, restart the
services and confirm data persistence on a Docker-enabled machine. Then validate
schema initialization, demo accounts and frontend login once those dependencies
are available. Configuration review alone is not runtime evidence.
