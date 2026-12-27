# Static analysis and technical debt · US-52

FleetSync CI calls SonarQube on PRs to develop and main, pushes to those branches and version tags. A manual scan is also available.
On Linux with Docker, curl, OpenSSL and jq, run `bash scripts/sonar.sh` from a clean checkout.
Each scan uses an isolated temporary Community Build server with a loopback port.
No stored credentials or external Sonar account are needed. The server and volumes are removed on exit.
This is a snapshot. There is no historical baseline or imported test coverage.
Use the existing backend and frontend CI artifacts for test coverage.

Download the sonar-report artifact from the workflow for the exact submission commit.
Attach report.md and retain the four JSON files, including findings.json for individual remediation estimates. The report lists estimated remediation
minutes, code smells, bugs, vulnerabilities, duplication and priority issues. Inspect
priority.json for the first 500 critical or blocker issues. The release check uses the total
across all pages. Assign findings to the relevant module owners and re-run after fixes.

Develop publishes findings for triage. Pull requests targeting main, main pushes and version tags fail with any open critical
or blocker issue or a non-OK quality gate. A failed release scan does not undo a tag.
Check the develop report before proposing a release and verify the final commit separately.

## First scan review

Run 51367765785 flagged python:S930 on the scope argument in backend/app/shared/db.py.
FastAPI supports function-scoped dependencies since 0.121.0, the project's minimum.
The transaction must finish before sending the response. TransactionSession instantiates
the same FastAPI dependency descriptor directly. No scanner rule or source file was
excluded for this finding. Run backend/tests/test_db_session.py to check commit
failure and rollback behavior. See https://fastapi.tiangolo.com/advanced/advanced-dependencies/
