# Fleet Tracking System (FTS) · Sprint 4 Plan and Report · Final Release

> SENG 321 · Team 3 · Tags: `v1.0.0`, `v1.0.1`
> Owner: Mehmet Umut Oğuzcan (Scrum Master). Related: [`sprint-3.md`](sprint-3.md) · [`impediment_log.md`](impediment_log.md) · [`../product_backlog.md`](../product_backlog.md) · [`../test_plans_and_coverage.md`](../test_plans_and_coverage.md)
> Planned on 2026-12-24 from repository evidence, closed on 2026-12-27. Last day of Sprint 4: 2026-12-27 (milestone `Sprint 4`).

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

Result: 20 of 21 stories (60 of 61 SP) are delivered. The Product Owner moved US-06 (1 SP, Could) out of the release (#91).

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

## 3a. Status at close (2026-12-27)

25 pull requests were merged into `develop` in Sprint 4 up to #397, each reviewed and with passing CI. #398, #400, #401 and the release #399 close the sprint.

| Stories | Owner | Pull requests | Status |
|---|---|---|---|
| US-02, US-03 improvements: password reset, licence validation | Ahmet Can Vurmaz, Mustafa Düşünceli (screen) | #382, #392 | Done |
| US-06 update driver profile | Ahmet Can Vurmaz | – | Moved out of the release by the Product Owner (#91) |
| US-09, US-10, US-16, US-17 | Ali Eren Kurt | #378, #394 | Done |
| US-28 damage reports; pickup window and mileage limit | Mehmet Umut Oğuzcan | #375 | Done |
| US-30, US-31 | Abdullah Tecimen | #383 | Done |
| US-32 trip expenses | Ahmet Tarık Orhan (API), Mustafa Düşünceli (screen) | #391, #393 | Done |
| US-33 – US-37 | Deniz Alp Oniki | #376 | Done |
| US-44, US-45 | Mustafa Düşünceli | #370, #373 (US-44 form: #361) | Done |
| US-50 end-to-end demo test | Abdullah Tecimen | #384 | Done |
| US-51 integration tests on PostgreSQL | Abdullah Tecimen | #389, #395 | Done |
| US-52 SonarQube | Deniz Alp Oniki | #377 | Done; final report on the release commit |
| Reservation fixes and the fuel facade | Ahmet Tarık Orhan | #371, #372, #386, #387 | Done |
| Users and licences, vehicle details and damage screens | Mustafa Düşünceli | #379, #385 | Done |
| One-command demo startup | Deniz Alp Oniki | #388 | Done |
| Final demo scenario, PO acceptance log, traceability | Ahmet Can Vurmaz | #397, #400 | Done |
| Integration and E2E test report | Abdullah Tecimen | #396 | Done |
| Full CI gate and submission archive | Deniz Alp Oniki | #398 | Done |
| `develop` → `main`, tag `v1.0.0` | Deniz Alp Oniki | #399 | Release step |

## 4. Merge order (2026-12-24)

Merged on 2026-12-24: #376, #377, #378, #385, #386, #387, #388. The planned order for the four pull requests still open at that time, one by one, each after **Update branch** and green checks:

1. #383 (fuel, US-30 and US-31)
2. #389 (integration tests, US-51): built on #383
3. #384 (end-to-end demo test, US-50)
4. #382 (password reset, licence validation)

All four were merged on the same evening: #382, #383, #389, #384. Checked locally before the merges: the four pull requests together on `develop` merge without conflicts and pass 647 backend tests, including the integration tests on PostgreSQL 16, and 166 frontend tests; import-linter is green.

## 5. Timeline

| Date | Goal |
|---|---|
| 2026-12-24 (Thu) | Merge the approved PRs; answer the open reviews (twelve PRs merged) |
| 2026-12-25 (Fri) | US-30, US-31, US-50 and US-51 in `develop`; stand-up. **Feature freeze in the evening:** only bug fixes afterwards |
| 2026-12-26 (Sat) | Full demo rehearsal on `docker compose up` with the seed data; bug fixes; integration and E2E test report, SonarQube report |
| 2026-12-27 (Sun) | Final report and `CONTRIBUTIONS.md`; `develop` → `main`, tag `v1.0.0`, submission ZIP |

## 6. Final deliverables

From [`raci_matrix.md`](../raci_matrix.md) §3.2.

| Deliverable | Accountable | Status |
|---|---|---|
| Integration and E2E test report | Abdullah Tecimen | Done: [`integration_and_e2e_test_report.md`](../integration_and_e2e_test_report.md) (#396) |
| SonarQube and technical debt report on the final commit | Deniz Alp Oniki | [`sonarqube-final.md`](../sonarqube-final.md); report produced again on the release commit (#398) |
| Live demo scenario, updated for the final release | Ahmet Can Vurmaz | Done: [`final_demo_and_po_log.md`](final_demo_and_po_log.md) (#397, #400) |
| Architectural defence | Ali Eren Kurt | Defence notes updated (stand-up 2026-12-27) |
| Sprint records, impediment log, burndown, `CONTRIBUTIONS.md` | Mehmet Umut Oğuzcan | Done: this file, [`impediment_log.md`](impediment_log.md), [`CONTRIBUTIONS.md`](../../CONTRIBUTIONS.md) |
| Peer assessment organisation | Mehmet Umut Oğuzcan | Open |
| `develop` → `main`, tag `v1.0.0` | Deniz Alp Oniki | #399 |

## 7. Burndown

Story points still open, counted when the story works on `develop` (US-44 counts when its backend, #383, is merged).

| Date | Remaining SP | Ideal | Note |
|---|---|---|---|
| 2026-12-23 | 57 | 57 | Sprint start: 61 SP minus US-22 and US-25 (4 SP), merged in Sprint 3 |
| 2026-12-24 | 3 | 43 | US-28 (#375), US-33 – US-37 (#376), US-45 (#370 with #376), US-52 (#377), US-09, US-10, US-16, US-17 (#378), US-30, US-31, US-44 (#383), US-51 (#389) and US-50 (#384) merged (54 SP) |
| 2026-12-25 | 1 | 28 | US-32 merged (#391, #393) |
| 2026-12-26 | 0 | 14 | US-06 (1 SP) moved out of the release by the Product Owner (#91, recorded in #397) |
| 2026-12-27 | 0 | 0 | Submission |

## 8. Sprint 3 retrospective

Collected asynchronously on WhatsApp from 2026-12-24. Ahmet Can Vurmaz's answer is mainly about his Sprint 4 work on #382.

| Member | Went well | Was hard | Change in Sprint 4 |
|---|---|---|---|
| Ahmet Can Vurmaz | The API-first setup (`docs/openapi.yaml`) and the CI checks caught errors early, #382 was merged with all four checks green; quick and precise answers from teammates, among them Ali Eren | The Codespaces storage quota was full, so the OpenAPI indentation and `schema.d.ts` had to be corrected by hand in the browser (IMP-08); issues do not close automatically on merges into `develop`, so #86 – #90, #315 and #316 stayed open after Sprint 3 | Check the indentation and run `npm run gen:api` before opening a PR that changes `docs/openapi.yaml`; delete unused Codespaces early; close linked issues right after the merge; update the traceability matrix and the demo log step by step |
| Mehmet Umut Oğuzcan | `handover` finished with an end-to-end test through the real modules; the `TripCompletedEvent` contract was agreed with the Architect in one day; all 31 stories merged by the deadline | Pickup (#352) waited four days for functions of two other modules; most merges came in the last two days; an addition error in the burndown was found only at the close | Agree a fixed merge order and test the open pull requests together; ask for the other modules' functions on the first day |
| Ali Eren Kurt | All 31 stories were in `develop` on time; freezing the API contract in Sprint 2 let frontend and backend work in parallel | Most backend PRs waited for one code owner's approval (his own); on 2026-12-09, 21 PRs were open and the burndown was above the ideal line | Add a second reviewer to PRs from the start; write the merge order of dependent PRs in their descriptions; review on the same day |
| Abdullah Tecimen | The coverage gate (US-49) runs in CI, so tests and the 50% limit are checked on every PR; writing the OpenAPI contract first let frontend and backend work without waiting for each other; reviews were quick, and errors found in them (duplicate receipt, unrealistic mileage) were fixed before the merge | Modules depended on each other: fuel anomalies waited for the reservation facade and reports for the expense model, so some PRs had to queue; frequent merge conflicts in shared files such as `openapi.yaml` and `schema.d.ts`; time-dependent tests failed around midnight | – |
| Deniz Alp Oniki | The Docker Compose integration and the CI/CD checks made the system run in different environments | Modules depended on each other, and the integrations were left to the last days | Start the integration tests earlier and automate more of the delivery process |
| Ahmet Tarık Orhan | All Sprint 3 reservation and carpool stories (US-18 – US-21, US-23, US-24), US-22 and US-25 from the Final scope and the handover facade (#358) were in `develop` early and worked end to end with the frontend | #332 – #338 changed the same reservation files in parallel, so conflicts had to be solved after every merge; approvals waited for one reviewer, which slowed the merge order | Small, focused PRs opened one after another; answer reviews on the same day; close the issues of merged work at once |
| Mustafa Düşünceli | Screens were built against `openapi.yaml` without waiting for the backend and worked with few changes when the endpoints arrived | Work items waited for each other, so the screens could be tested with real data only late | Smaller and earlier PRs, reviewed on the same day |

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

### Stand-up · 2026-12-24
Present (async, WhatsApp): Mehmet Umut Oğuzcan, Ali Eren Kurt, Abdullah Tecimen, Deniz Alp Oniki, Ahmet Tarık Orhan · No answer: Ahmet Can Vurmaz, Mustafa Düşünceli

| Member | Done since last stand-up | Next | Blocker |
|---|---|---|---|
| Ahmet Can Vurmaz | – | – | – |
| Mehmet Umut Oğuzcan | Sprint 4 plan, merge order and 23 December stand-up merged (#390); tested the open pull requests together on `develop` | Retrospective answers, final report, `CONTRIBUTIONS.md` | None |
| Ali Eren Kurt | #378 merged (US-09, US-10, US-16, US-17, mileage limit for service records), 12 linked issues closed; approved #382, #383, #385 – #389 | Review new PRs; join the demo rehearsal on Saturday | None |
| Abdullah Tecimen | #383 merged (US-30, US-31) after two fixes from the reviews: 10,000 km upper limit for receipts (TC-FUEL-18) and very high deviations stored at the column limit (TC-FUEL-19); #389 merged (US-51, separate CI workflow); #384 merged (US-50), all 7 demo steps pass; reviewed #385 | US-32 trip expenses (#220 – #222; the API was then delivered by Ahmet Tarık Orhan in #391); last end-to-end run of the demo before 12-27 | None |
| Deniz Alp Oniki | #376 (reports), #377 (SonarQube) and #388 (demo startup, CI) merged; demo data loads automatically; frontend tests run on every PR; 557 tests passed with 98.15% coverage; no critical finding or vulnerability in SonarQube; finished issues closed | Branch protection rules, open reviews, final release and integration checks | Frontend and Docker checks are not yet required for merging (answered by #398) |
| Ahmet Tarık Orhan | #386 merged (2-hour pickup window in `has_reservation_at`); #387 merged (conflict check also covers shared rides, missing error branches tested); approved #382, #383, #385, #389 | Ready for the final release and the last demo rehearsal | None |
| Mustafa Düşünceli | – | – | – |

### Stand-up · 2026-12-27 (final)
Present (async, WhatsApp): all seven members · Absent: —

| Member | Done since 2026-12-24 | Next | Blocker |
|---|---|---|---|
| Ahmet Can Vurmaz | #382 merged (password reset, licence validation, OpenAPI 1.1.0); #397 merged (traceability matrix v2.0, final demo and PO log); #400 merged (US-10 rule update moved to an optional API check in demo step 3); issues #69, #86 – #90, #153 – #155, #315, #316, #380, #381 closed; US-06 (#91) postponed and documented | – | None |
| Mehmet Umut Oğuzcan | Final report and `CONTRIBUTIONS.md` (#401); reviewed #400 | Review of the release #399, submission | None |
| Ali Eren Kurt | #378 merged; maintenance tests that failed around midnight fixed (#394); #398 approved; all own issues closed; architectural defence notes updated | Review #401, approve #399 | None |
| Abdullah Tecimen | #383 (US-30, US-31), #389 (US-51) and #384 (US-50) merged in the agreed order, the jury demo passes all 7 steps in CI; the integration test that failed after 22:00 fixed (#395); integration and E2E test report added (#396); #385 approved; issues of US-30, US-31, US-50, US-51, F7.1, F7.2 and E7 closed | Close #174; close #78 together with Deniz Alp Oniki | None. Known limitation without effect on the submission: one identity test can fail between 00:00 and 03:00 on computers set to Istanbul time; CI runs in UTC |
| Deniz Alp Oniki | CI/CD checks extended, SonarQube technical debt report and automatic submission package prepared (#398); release pull request opened (#399) | Merge #398, final release, `v1.0.0` tag, check of the submission package | None |
| Ahmet Tarık Orhan | #386 (2-hour pickup window in `has_reservation_at`), #387 (conflict check for drivers and passengers of shared rides, tests for missing error branches) and #391 (US-32 expenses API and cost report integration, taken over in agreement with Abdullah Tecimen) merged; issues #72, #73, #82, #160 – #162, #220 – #222 closed; approved #382, #383, #385, #389, #392 – #397 and the release #399 | Live jury demo (reservation, carpool and conflict checks) | None |
| Mustafa Düşünceli | #385 (vehicle details and damage screens), #392 (set password) and #393 (expenses screen) merged; found errors in #383 and #391 during the reviews and approved them after the fixes; reported the tests that failed at night, fixed in #394 and #395; #77, #117, #118 and #169 – #172 closed | Review of #399, demo | None |

**Demo rehearsal:** done; all seven steps ran without a problem (Ali Eren Kurt). CI also builds the system with Docker Compose on every pull request and runs the same seven steps (Mustafa Düşünceli).

## 9a. Sprint review (2026-12-27, written by the Scrum Master from repository evidence)

- **Increment:** 20 of 21 stories of the sprint are in `develop`, so all Must and Should stories of the backlog are delivered. Only US-06 (Could) was moved out.
- **Quality:** `develop` with #398 and #400 passes 664 backend tests on PostgreSQL 16 with 98% coverage; import-linter is green. The team rehearsed the demo without problems, and the automated jury demo passes all seven steps on the Docker Compose stack (#384, [test report](../integration_and_e2e_test_report.md)).
- **Found by using the product:** the frontend owner found the early pickup, the 9,999,999 km input and three reservation errors while testing the screens against the real API. They were fixed in #372, #375, #378 and #383, with the same mileage limit in all three modules.
- **Process:** the fixed merge order worked. Twelve pull requests were merged on 2026-12-24, and the burndown stayed below the ideal line. The first Sprint 4 pull requests came eight days after Sprint 3 ended, so the work was again concentrated in a few days.

## 10. Risks

| Risk | Impact | Response |
|---|---|---|
| 20 of the last 24 SP, including the two open Must stories, are with one member (Abdullah Tecimen) | US-50 or US-51 slips past the deadline | US-32 is dropped first; #383, #384 and #389 are open and tested together, their reviews are answered the same day |
| Reviews wait for one code owner again (IMP-07) | Merges slip to the last day | Each open PR has a named reviewer in §3; answer on the same day |
| The full journey has not yet run on Docker Compose with every PR merged | A problem shows up only in the live demo | Rehearsal on 2026-12-26, one day before submission |

## 11. Submission checklist

- [x] All Must stories merged (US-34, US-35, US-36, US-50, US-51)
- [x] End-to-end demo test green on `develop` (#384, #396)
- [x] Demo rehearsal done, seven steps without a problem (stand-up 2026-12-27)
- [x] Coverage ≥ 50% (98%) and import-linter green on the release candidate; checked again by CI on #399
- [x] SonarQube quality gate checked on the final commit (`v1.0.0`)
- [x] Integration and E2E test report in `docs/` (#396)
- [x] `CONTRIBUTIONS.md` updated with Sprint 4 work
- [ ] Peer assessment collected
- [x] `v1.0.0` tag on `main`
- [ ] ZIP and repository link uploaded on Teams
