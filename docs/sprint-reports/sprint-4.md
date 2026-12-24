# FleetSync · Sprint 4 Plan and Report · Final Release

> SENG 321 · Team 3 · Tag: `v1.0.0`
> Owner: Mehmet Umut Oğuzcan (Scrum Master). Related: [`sprint-3.md`](sprint-3.md) · [`impediment_log.md`](impediment_log.md) · [`../product_backlog.md`](../product_backlog.md) · [`../test_plans_and_coverage.md`](../test_plans_and_coverage.md)
> Planned on 2026-12-24 from repository evidence. Last day of Sprint 4: 2026-12-27 (milestone `Sprint 4`).

## 1. Sprint goal

Deliver the final release: the jury demo journey runs from start to end on the Docker Compose stack and is covered by an automated test, the management reports work on real data, and the project is ready for the live demo and the architectural defence.

## 2. Scope

The `Final` stories of the product backlog: **21 stories, 61 story points**, of which 5 are Must (19 SP).

| Owner | Must | Should | Could | SP |
|---|---|---|---|---|
| Ahmet Can Vurmaz | – | – | US-06 | 1 |
| Mehmet Umut Oğuzcan | – | US-28 | – | 3 |
| Ali Eren Kurt | – | US-09, US-10, US-16 | US-17 | 9 |
| Abdullah Tecimen | US-50, US-51 | US-30, US-31 | US-32 | 20 |
| Deniz Alp Oniki | US-34, US-35, US-36 | US-33, US-52 | US-37 | 16 |
| Ahmet Tarık Orhan | – | US-22 | US-25 | 4 |
| Mustafa Düşünceli | – | US-44, US-45 | – | 8 |

If time runs out, the Could stories are dropped first: US-32 and US-06 have no pull request yet.

## 3. Status at planning (2026-12-24, evening)

"Done" means merged into `develop`.

| Item | Owner | Issue | PR | Status |
|---|---|---|---|---|
| US-22 cancel, US-25 leave a ride | Ahmet Tarık Orhan | #59, #62 | #337, #338 | Done in Sprint 3 |
| US-28 damage reports; pickup window and mileage limit | Mehmet Umut Oğuzcan | #130 (#208, #209) | #375 | Done |
| Users and licences screen, mobile layout, input checks | Mustafa Düşünceli | #77 | #379 | Done |
| Reservation validation, pickup window in the fuel facade | Ahmet Tarık Orhan | | #371, #372, #386 | Done |
| US-45 reports dashboard | Mustafa Düşünceli | #118 | #370 | Done |
| US-44 fuel form and history screen | Mustafa Düşünceli | #117 | #361, #373 | Screens merged; history needs #383 |
| US-33 – US-37 summary, cost, carbon, utilisation, CSV | Deniz Alp Oniki | #121 – #125 | #376 | Done |
| US-52 SonarQube | Deniz Alp Oniki | #106 | #377 | Done |
| US-09, US-10, US-16, US-17 | Ali Eren Kurt | #94, #95, #101, #102 | #378 | Done |
| Vehicle details, damage reports and number plates screens | Mustafa Düşünceli | #94 | #385 | Done |
| US-30, US-31 fuel history, consumption, anomalies | Abdullah Tecimen | #80, #81 | #383 | Approved, ready to merge |
| US-50 end-to-end test of the jury demo | Abdullah Tecimen | #84 (#227 – #229) | #384 | In review (Deniz Alp Oniki) |
| US-51 API integration tests on PostgreSQL | Abdullah Tecimen | #85 (#230 – #234) | #389 | In review (Deniz Alp Oniki, Mustafa Düşünceli); merges after #383 |
| Password reset, licence validation | Ahmet Can Vurmaz | #380, #381 | #382 | In review (Mustafa Düşünceli) |
| Overlapping joined rides | Ahmet Tarık Orhan | | #387 | Done |
| One-command demo startup on Compose | Deniz Alp Oniki | #104, #105 | #388 | Done |
| US-06 update driver profile | Ahmet Can Vurmaz | #91 | | Not started (Could) |
| US-32 trip expenses | Abdullah Tecimen | #82 | | Not started (Could) |

## 4. Merge order

Merged on 2026-12-24: #376, #377, #378, #385, #386, #387, #388. The four open pull requests are merged one by one, each after **Update branch** and green checks:

1. #383 (fuel, US-30 and US-31)
2. #389 (integration tests, US-51): built on #383
3. #384 (end-to-end demo test, US-50)
4. #382 (password reset, licence validation)

Checked locally on 2026-12-24: the four pull requests together on `develop` merge without conflicts and pass 647 backend tests, including the integration tests on PostgreSQL 16, and 166 frontend tests; import-linter is green.

## 5. Timeline

| Date | Goal |
|---|---|
| 2026-12-24 (Thu) | Merge the approved PRs; answer the open reviews (seven PRs merged) |
| 2026-12-25 (Fri) | US-30, US-31, US-50 and US-51 in `develop`; stand-up. **Feature freeze in the evening:** only bug fixes afterwards |
| 2026-12-26 (Sat) | Full demo rehearsal on `docker compose up` with the seed data; bug fixes; integration and E2E test report, SonarQube report |
| 2026-12-27 (Sun) | Final report and `CONTRIBUTIONS.md`; `develop` → `main`, tag `v1.0.0`, submission ZIP |

## 6. Final deliverables

From [`raci_matrix.md`](../raci_matrix.md) §3.2.

| Deliverable | Accountable | Status |
|---|---|---|
| Integration and E2E test report | Abdullah Tecimen | Open |
| SonarQube and technical debt report on the final commit | Deniz Alp Oniki | #377 |
| Live demo scenario, updated for the final release | Ahmet Can Vurmaz | Open |
| Architectural defence | Ali Eren Kurt | Open |
| Sprint records, impediment log, burndown, `CONTRIBUTIONS.md` | Mehmet Umut Oğuzcan | This file; closed on 2026-12-27 |
| Peer assessment organisation | Mehmet Umut Oğuzcan | Open |
| `develop` → `main`, tag `v1.0.0` | Deniz Alp Oniki | Open |

## 7. Burndown

Story points still open, counted when the story works on `develop` (US-44 counts when its backend, #383, is merged).

| Date | Remaining SP | Ideal | Note |
|---|---|---|---|
| 2026-12-23 | 57 | 57 | Sprint start: 61 SP minus US-22 and US-25 (4 SP), merged in Sprint 3 |
| 2026-12-24 | 24 | 43 | US-28 (#375), US-33 – US-37 (#376), US-45 (#370 with #376), US-52 (#377) and US-09, US-10, US-16, US-17 (#378) merged (33 SP). 21 SP wait in open pull requests (US-30, US-31, US-44, US-50, US-51), 3 SP (US-06, US-32) are not started |
| 2026-12-25 | | 28 | |
| 2026-12-26 | | 14 | |
| 2026-12-27 | | 0 | Submission |

## 8. Sprint 3 retrospective

Collected asynchronously on WhatsApp from 2026-12-24.

| Member | Went well | Was hard | Change in Sprint 4 |
|---|---|---|---|
| Ahmet Can Vurmaz | | | |
| Mehmet Umut Oğuzcan | | | |
| Ali Eren Kurt | | | |
| Abdullah Tecimen | | | |
| Deniz Alp Oniki | | | |
| Ahmet Tarık Orhan | | | |
| Mustafa Düşünceli | | | |

## 9. Stand-up records

<!-- Copy this block for every stand-up. Write only what was actually said. -->

### Stand-up · YYYY-MM-DD
Present: …  · Absent: …

| Member | Done since last stand-up | Next | Blocker |
|---|---|---|---|
| Ahmet Can Vurmaz | | | |
| Mehmet Umut Oğuzcan | | | |
| Ali Eren Kurt | | | |
| Abdullah Tecimen | | | |
| Deniz Alp Oniki | | | |
| Ahmet Tarık Orhan | | | |
| Mustafa Düşünceli | | | |

### Stand-up · 2026-12-23
Present (async, WhatsApp, 2026-12-23 – 12-24): all seven members · Absent: —

| Member | Done since last stand-up | Next | Blocker |
|---|---|---|---|
| Ahmet Can Vurmaz | Password reset for fleet managers (#380) and licence year and character checks (#381) in #382; `docs/openapi.yaml` indentation fixed and the frontend API types regenerated, all four checks green | Update the branch and merge #382 | Waited for reviews of #382 (Mustafa Düşünceli still open). GitHub Codespaces storage quota is full, so edits are made in the browser |
| Mehmet Umut Oğuzcan | US-28 damage reports, 2-hour pickup window and 10,000 km mileage limit (#375); reviewed #376 and #378; opened the `Sprint 4` milestone and closed `Sprint 3` | Sprint 4 plan, burndown, Sprint 3 retrospective; final report | None |
| Ali Eren Kurt | US-09, US-10, US-16, US-17 and the mileage limit for service records (#378); approved #375, #376, #377, #385, #386, #387, #388; asked for fixes on #382 and #383 | Merge #378 and close its issues; review #382 and #383 again (all done on 12-24) | None |
| Abdullah Tecimen | US-30 and US-31: receipt history, consumption, anomalies, duplicate receipt check, 51 new tests, 14/14 scenarios on PostgreSQL; checked `has_reservation_at` (#371); ran the whole demo with the pickup window (API 20/20, UI 7/7 steps) | Fuel PR (#213 – #219), US-50 Playwright test in CI (#227 – #229), US-51 PostgreSQL integration tests (#230 – #234); US-32 only if time allows | Fuel receipts between pickup and `startAt` were marked `OUTSIDE_RESERVATION`; solved on 12-24 by #386 |
| Deniz Alp Oniki | Report endpoints with CSV export (#376) and SonarQube with the technical debt report (#377); tested with the frontend on a real database | Merge both PRs, repeat the integration tests, check CI/CD and release preparation | Waited for approvals; #376 merged on 12-24 |
| Ahmet Tarık Orhan | Closed #55 – #62; `has_reservation_at` facade for US-31 (#371); three reservation fixes found by the frontend: past dates, overlapping bookings of the same user, `cancelReason` (#372); approved #370 and #373 | Second reviewer on backend PRs; more `reservation/api.py` functions if reporting needs them | None |
| Mustafa Düşünceli | #379 open (users and licences, mobile layout, input checks); damage, vehicle details and expense screens ready | PR for those screens (#385) | Waited for #379, #375 and #376 (merged since), #378, and the fuel and expense endpoints |

## 10. Risks

| Risk | Impact | Response |
|---|---|---|
| 20 of the last 24 SP, including the two open Must stories, are with one member (Abdullah Tecimen) | US-50 or US-51 slips past the deadline | US-32 is dropped first; #383, #384 and #389 are open and tested together, their reviews are answered the same day |
| Reviews wait for one code owner again (IMP-07) | Merges slip to the last day | Each open PR has a named reviewer in §3; answer on the same day |
| The full journey has not yet run on Docker Compose with every PR merged | A problem shows up only in the live demo | Rehearsal on 2026-12-26, one day before submission |

## 11. Submission checklist

- [ ] All Must stories merged (US-34, US-35, US-36, US-50, US-51)
- [ ] End-to-end demo test green on `develop`
- [ ] Demo rehearsal on `docker compose up` done
- [ ] Coverage ≥ 50% and import-linter green on the final commit
- [ ] SonarQube quality gate checked on the final commit
- [ ] Integration and E2E test report in `docs/`
- [ ] `CONTRIBUTIONS.md` updated with Sprint 4 work
- [ ] Peer assessment collected
- [ ] `v1.0.0` tag on `main`
- [ ] ZIP and repository link uploaded on Teams
