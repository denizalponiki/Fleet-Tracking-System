# Sprint 3 DevOps evidence

Team project: [FleetSync](https://github.com/denizalponiki/Fleet-Tracking-System)  
DevOps role owner: Deniz Alp Oniki (@denizalponiki)  
Status: evidence collected for the sprint report. Release verification is pending.

| Work | Evidence | Remaining |
| --- | --- | --- |
| CI and coverage (#105) | [Backend Tests on develop](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/47899396068), [QA workflow and 50% threshold](https://github.com/denizalponiki/Fleet-Tracking-System/pull/331), [active branch rules](https://github.com/denizalponiki/Fleet-Tracking-System/rules/25779724) | Capture checks and coverage for the actual MVP release commit. |
| Docker Compose (#103) | [Docker changes](https://github.com/denizalponiki/Fleet-Tracking-System/pull/340), [successful backend and PostgreSQL smoke test](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/47898285361) | Review #340 and verify the three-service build. The [frontend preview run](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/47900305288) stopped before jobs ran. |
| Demo seed data (#104) | [Seed changes and test](https://github.com/denizalponiki/Fleet-Tracking-System/pull/341) | Verify in the initialized demo database and integrate startup and remaining domain fixtures. |
| Frontend integration | [DevOps review](https://github.com/denizalponiki/Fleet-Tracking-System/pull/310#pullrequestreview-6227913337) | Integrate the frontend and verify the team-selected MVP flow with real data. |

GitHub requires Validate OpenAPI and Tests and coverage on develop and main.
The QA workflow runs the tests with a 50% unit coverage threshold.

Before submission, link the approved release PR, the `v0.3.0-mvp` tag, the test
and coverage evidence for that revision, and the team demo. Record the tested
login and MVP flow, the environment used, and its result.
