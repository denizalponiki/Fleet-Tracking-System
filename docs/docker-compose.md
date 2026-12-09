# Docker Compose development setup

Refs #103. This setup runs PostgreSQL 16, the Python 3.12 backend and the integrated React frontend.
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
6. Open http://localhost:8080/login; API health is at http://localhost:8000/api/v1/health.

The API is bound to localhost on the host machine. PostgreSQL is reachable only
inside the Compose network. The API starts after PostgreSQL reports ready and
runs as a non-root user. Runtime dependencies come from the committed lockfile;
development dependencies and local secrets are excluded from the image.

## Scope and dependencies

The backend image includes `alembic.ini`, `migrations/` and `scripts/`. The scripts package is initially empty until #104 merges. Run the demo seed explicitly after startup; no passwords or demo records are injected automatically by this PR.

- A healthy API confirms database connectivity, **not schema or demo readiness**.
- The backend runs `alembic upgrade head` before starting Uvicorn. Migration failure prevents API startup. The initial revision creates the schema and default maintenance rules.
- The integrated frontend uses the real API through Nginx; Prism is not used.
- Demo seed data belongs to #104 and follows sprint2_seed_data_design.md.
- Existing backend tests and the coverage gate from #331 remain unchanged.
- Full #103 acceptance requires all three services and a verified login page.
  Runtime CI evidence is required before marking #103 complete.

## Stop and troubleshooting

`docker compose down` stops services while preserving the named database volume.
Existing PostgreSQL volumes retain their original credentials; changing .env does
not change the database role password. Do not delete the volume to fix credentials
unless you intentionally want to discard its data.

Use `docker compose ps` and `docker compose logs backend db` to inspect startup.
A missing JWT_SECRET or DATABASE_URL fails configuration early.
A 503 health response indicates that the backend cannot query the database.

## Frontend integration

The default Compose command builds all three services from the current branch.
Open http://localhost:8080/login. Nginx preserves /api/v1 when forwarding to
backend:8000 and serves index.html for browser routes. Real login requires
demo accounts (#104); tables are initialized by Alembic on startup.

## Validation scope

Build the image, start the services, verify the health response, restart the
services and confirm data persistence on a Docker-enabled machine. The smoke workflow also verifies the migration revision and default rules. Demo accounts and frontend login still require #104. Configuration review alone is not runtime evidence.
