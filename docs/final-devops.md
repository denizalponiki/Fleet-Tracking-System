# Fleet Tracking System (FTS) · Final DevOps evidence

SENG 321 · Team 3 · Deniz Alp Oniki · [Repository](https://github.com/denizalponiki/Fleet-Tracking-System) · Target release [v1.0.1](https://github.com/denizalponiki/Fleet-Tracking-System/releases/tag/v1.0.1)

## Verify a submission

Open `evidence/revision.txt` in the downloaded FTS archive. Its first line
is the tested SHA and the second links to the workflow run. A PR archive is a
candidate. For submission, use the successful run matching the tag on main.
Check the separate [OpenAPI job](https://github.com/denizalponiki/Fleet-Tracking-System/actions/workflows/openapi-lint.yml) for the same revision.

| Evidence inside the archive | What it verifies |
| --- | --- |
| `evidence/sonar-report-<SHA>/report.md` | Gate, debt minutes, severity, rule, file, line and remediation estimates |
| `evidence/integration-results/integration.xml` | Individual PostgreSQL integration test results |
| `evidence/e2e-playwright-report/playwright-report/index.html` | Chromium run of the seven jury demo steps |
| `evidence/coverage-report/coverage.xml` | Backend coverage, minimum 50% |
| `evidence/frontend-coverage/` | Frontend unit coverage |

See [QA's test report](integration_and_e2e_test_report.md) for scenario mappings,
[README](../README.md) for the one-command setup, and [deployment diagram](uml/deployment_diagram.md)
for service boundaries. The package exports tracked files from the tested commit.
Local .env files and a running database are never needed to build the archive.

## Technical debt baseline

[Develop scan c8c25f4](https://github.com/denizalponiki/Fleet-Tracking-System/actions/runs/51826175441)
measured 12,741 non-comment lines, 0.2% duplication and ten code smells with
95 minutes of estimated remediation. The gate passed with zero bugs,
vulnerabilities, critical or blocker issues. This is the pre-release baseline.
Use the report matching the submitted SHA for final numbers.

The scan covers backend/app and frontend/src, excluding generated API types
and frontend test files. The disposable server measures a single revision.
Coverage comes from the separate test jobs. For any regression, use the
reported file path and CODEOWNERS to assign the fix, then rerun the checks.
Critical or blocker findings or a failing gate stop the main or tag build.

## Release procedure

1. Merge reviewed work into develop. Confirm the sprint report, PO acceptance,
   contribution log and test report match the agreed scope.
2. Open develop → main for review. Under [#105](https://github.com/denizalponiki/Fleet-Tracking-System/issues/105)
   the required Tests and coverage result combines backend tests, import rules,
   frontend, Compose, integration, Playwright and successful Sonar execution.
   Failed, cancelled or skipped dependencies cannot pass the aggregate check.
3. After approval, merge and check the exact main commit, including the package
   and [Sonar gate](sonarqube-final.md). DevOps tags that verified commit v1.0.1.
4. Download the tag run's FTS ZIP. Match its SHA against the tag and
   [#106](https://github.com/denizalponiki/Fleet-Tracking-System/issues/106).
   Rehearse with a fresh project, then provide the ZIP and repository link to
   the submission owner. Keep peer assessments outside the public repository.
