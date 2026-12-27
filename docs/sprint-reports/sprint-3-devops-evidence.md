# Sprint 3 DevOps evidence

Team project: [Fleet Tracking System (FTS)](https://github.com/denizalponiki/Fleet-Tracking-System)  
DevOps role owner: Deniz Alp Oniki (@denizalponiki)  
Status (2026-12-14): evidence updated for delivery. Final release verification is pending.

| Work | Evidence | Remaining |
| --- | --- | --- |
| CI and coverage (#105) | [Backend Tests on develop](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/47899396068), [QA workflow and 50% threshold](https://github.com/denizalponiki/Fleet-Tracking-System/pull/331), [active branch rules](https://github.com/denizalponiki/Fleet-Tracking-System/rules/25779724) | Capture checks and coverage for the actual MVP release commit. |
| Docker Compose (#103) | [Docker changes](https://github.com/denizalponiki/Fleet-Tracking-System/pull/340), [successful backend and PostgreSQL smoke test](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/47898285361) | [Full-stack smoke passed](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/48839346261), including migration, proxy and persistence. Latest branch sync requires fresh CI and merge. |
| Demo seed data (#104) | [Seed changes and test](https://github.com/denizalponiki/Fleet-Tracking-System/pull/341) | #341 merged; four accounts, three locations, three vehicles and maintenance plans included. Seed is explicit; Ali reported successful runtime verification. Final release demo still pending. |
| Frontend integration | [DevOps review](https://github.com/denizalponiki/Fleet-Tracking-System/pull/310#pullrequestreview-6227913337) | Frontend integrated into Compose; verify complete MVP flow with real seeded data. |

GitHub requires Validate OpenAPI and Tests and coverage on develop and main.
The QA workflow runs the tests with a 50% unit coverage threshold.

Before submission, link the approved release PR, the `v0.3.0-mvp` tag, the test
and coverage evidence for that revision, and the team demo. Record the tested
login and MVP flow, the environment used, and its result.
