# Fleet Tracking System (FTS) - Smart Fleet Management, Periodic Maintenance & Carpooling Platform

SENG 321 Software Engineering Term Project

The product name is Fleet Tracking System (FTS). The working name FleetSync remains only in earlier
releases and in technical names, such as the demo accounts, the Docker project and problem type URIs.

## Team Roles & RACI Assignments
- **Product Owner & Requirements Engineer:** Ahmet Can Vurmaz
- **Scrum Master & Agile Process Coach:** Mehmet Umut Oğuzcan
- **Lead Software Architect & Technical Lead:** Ali Eren Kurt
- **DevOps & CI/CD Infrastructure Engineer:** Deniz Alp Oniki
- **Quality Assurance & Test Automation Engineer:** Abdullah Tecimen
- **Implementation & Integration Engineer (Backend & API):** Ahmet Tarık Orhan
- **Implementation & Integration Engineer (Frontend & UI):** Mustafa Düşünceli

## Run the jury demo

Install Docker with Compose v2. From a clean checkout, copy `.env.example` to `.env`.
Set matching PostgreSQL credentials and DATABASE_URL (host `db`), a random JWT_SECRET
and a separate DEMO_SEED_PASSWORD of at least eight characters. Keep .env private.
Use a fresh project volume and free ports 8080 and 8000.

```sh
docker compose -p fleetsync-demo -f docker-compose.yml -f compose.demo.yml up --build -d --wait
```

Open [the login page](http://localhost:8080/login). Sign in with the demo password
and one of the following accounts.

| Task | Account |
| --- | --- |
| Request and drive | driver@fleetsync.example |
| Join a ride | passenger@fleetsync.example |
| Record service | maintenance@fleetsync.example |
| Inspect reports | manager@fleetsync.example |

Stop with `docker compose -p fleetsync-demo down`. Data persists on restart.
For another clean rehearsal, change the project name in both commands. Avoid
reusing a database that already contains a completed trip. For an empty system
use [the standard setup](docs/docker-compose.md).

## Submission guide

- [Release checks and technical debt](docs/final-devops.md)
- [Integration and jury demo tests](docs/integration_and_e2e_test_report.md)
- [Deployment diagram](docs/uml/deployment_diagram.md) and [API contract](docs/openapi.yaml)
- [Sprint 4](docs/sprint-reports/sprint-4.md) and [individual contributions](CONTRIBUTIONS.md)
- [Seed data](docs/demo-seed.md) and [report calculations](docs/reporting-final.md)

Source directories are `backend/`, `frontend/` and `e2e/`. In an Actions submission
archive, open `evidence/revision.txt` for the exact commit and CI run.
