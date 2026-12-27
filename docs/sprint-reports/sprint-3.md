# Fleet Tracking System (FTS) · Sprint 3 Plan and Report · MVP and CI

> SENG 321 · Team 3 · Weeks 6–8 · Tag: `v0.3.0-mvp` · Weight: 25%
> Owner: Mehmet Umut Oğuzcan (Scrum Master). Related: [`sprint-2.md`](sprint-2.md) · [`impediment_log.md`](impediment_log.md) · [`../product_backlog.md`](../product_backlog.md) · [`../domain_events.md`](../domain_events.md)
> Planned on 2026-12-07. Last day of Sprint 3 and submission: 2026-12-14.

## 1. Sprint goal

Deliver the first working MVP: the jury demo journey runs end to end on the happy path with seed data (06 FS 101 is blocked, 06 FS 102 is recommended, reserved, picked up and moved to maintenance on return), and every pull request runs build and tests in GitHub Actions with at least 50% unit-test coverage.

## 2. Scope

Sprint 3 scope fixed by the Product Owner: **31 Must stories, 116 story points**.

| Owner | Module | Stories | SP |
|---|---|---|---|
| Ahmet Can Vurmaz | `identity` | US-01, US-02, US-03, US-04, US-05 | 16 |
| Ali Eren Kurt | `vehicle`, `maintenance` | US-07, US-08, US-11, US-12, US-13, US-14, US-15 | 25 |
| Ahmet Tarık Orhan | `reservation`, `carpool` | US-18, US-19, US-20, US-21, US-23, US-24 | 24 |
| Mehmet Umut Oğuzcan | `handover` | US-26, US-27 | 10 |
| Abdullah Tecimen | `fuel`, quality | US-29, US-49 | 6 |
| Deniz Alp Oniki | platform | US-46 (Docker Compose), US-47 (seed data), US-48 (CI pipeline) | 11 |
| Mustafa Düşünceli | `frontend` | US-38, US-39, US-40, US-41, US-42, US-43 | 24 |

## 3. Integration order and timeline

The modules depend on each other (ADR-002), so they are built in this order:

| Days | Date | Goal |
|---|---|---|
| D0–D2 | 2026-12-07 → 12-09 | `vehicle` + `maintenance` rule engine (US-07, US-08, US-11–US-15); CI runs tests with the 50% coverage gate (US-48); frontend skeleton merged (#310) |
| D3–D4 | 2026-12-10 → 12-11 | `reservation` + recommendation + conflict (US-19–US-21); `handover` + `TripCompletedEvent` (US-26, US-27); `fuel` (US-29); `carpool` (US-23, US-24); Docker Compose + seed data (US-46, US-47) |
| D5 | 2026-12-12 | Frontend moves from the Prism mock to the real API; integration fixes |
| D6 | 2026-12-13 | Demo rehearsal 1 on the seed data; coverage check; last fixes merged |
| D7 | 2026-12-14 | `develop` → `main`, tag `v0.3.0-mvp`, submission ZIP |

**Critical path:** `vehicle` and `maintenance` block `reservation` (US-12 trip blocking) and `handover` (US-13 return evaluation). `handover` also needs `reservation` (reservation state) and `vehicle` (odometer, status). The CI coverage gate must be on before most feature PRs land.

## 4. Status at planning (2026-12-07)

| Item | Owner | Issue | PR | Status |
|---|---|---|---|---|
| `identity` US-01 – US-05 | Ahmet Can Vurmaz | #311–#315 | #317–#321 | Done |
| Frontend skeleton (React, Vite, Tailwind, Prism mock, CI) | Mustafa Düşünceli | #309 | #310 | In review |
| US-18 list trip destinations | Ahmet Tarık Orhan | #55 | #323 | In review |
| US-29 record a fuel receipt | Abdullah Tecimen | #79 | #324 | In review |
| Commit before the response is sent (bug) | Ali Eren Kurt | #325 | #326 | In review |
| PO traceability updates and MVP demo scenario | Ahmet Can Vurmaz | #316 | #322 | In review |
| `vehicle` + `maintenance` (US-07, US-08, US-11 – US-15) | Ali Eren Kurt | #92–#100 | | Not started |
| CI: tests and 50% coverage gate (US-48) | Deniz Alp Oniki | #105 | | Not started |
| Docker Compose (US-46), seed data (US-47) | Deniz Alp Oniki | #103, #104 | | Not started |
| `reservation` US-19 – US-21 | Ahmet Tarık Orhan | #56–#58 | | Not started |
| `carpool` US-23, US-24 | Ahmet Tarık Orhan | #60, #61 | | Not started |
| `handover` US-26, US-27 | Mehmet Umut Oğuzcan | #128, #129 (tasks #202–#207) | | Not started |
| Frontend screens US-38 – US-43 | Mustafa Düşünceli | #111–#116 | | Not started |
| `develop` → `main`, tag `v0.3.0-mvp` | Deniz Alp Oniki | | | Not started |

## 4a. Status at close (2026-12-14)

All 31 Must stories (116 SP) are merged into `develop`, each through a reviewed pull request with passing CI.

| Stories | Owner | Pull requests | Status |
|---|---|---|---|
| `identity` US-01 – US-05 | Ahmet Can Vurmaz | #317 – #321 | Done |
| `vehicle` US-07, US-08; status and odometer API | Ali Eren Kurt | #347, #349, #355 | Done |
| `maintenance` US-11 – US-15 | Ali Eren Kurt | #350, #351, #356 | Done |
| Initial migration; commit before response | Ali Eren Kurt | #346, #326 | Done |
| `reservation` US-18 – US-21; handover facade | Ahmet Tarık Orhan | #323, #332 – #334, #358 | Done |
| `carpool` US-23, US-24 | Ahmet Tarık Orhan | #335, #336 | Done |
| `handover` US-26, US-27 | Mehmet Umut Oğuzcan | #329, #330, #352, #366 | Done |
| `fuel` US-29 | Abdullah Tecimen | #324, #344, #353, #363 | Done |
| Coverage ≥ 50% US-49 | Abdullah Tecimen | #331, #354 | Done (total about 97.5%) |
| Docker Compose US-46, seed data US-47, CI pipeline US-48 | Deniz Alp Oniki | #340, #341, #331, #342 | Done |
| Frontend US-38 – US-43 | Mustafa Düşünceli | #310, #339, #343, #348, #359 – #362, #364 | Done |
| PO traceability, MVP demo scenario and PO log | Ahmet Can Vurmaz | #322; #367 (demo step 2 licence class) | Done; #367 in review |
| Ahead of the Final release | Ahmet Tarık Orhan, Mustafa Düşünceli | #337 (US-22), #338 (US-25), #361 (US-44 form) | Merged early |
| `develop` → `main`, tag `v0.3.0-mvp` | Deniz Alp Oniki | | Release step |

Moved to the Final release: US-28 damage report endpoint (#208, #209; damages are already stored on return), fuel history (#117), reports dashboard (US-45, #118).

## 5. Burndown

Remaining story points of the 116 SP Sprint 3 scope, counted from merged PRs. Updated at every stand-up.

| Date | Remaining SP | Ideal | Note |
|---|---|---|---|
| 2026-12-04 | 116 | 116 | Sprint 3 starts (planning message) |
| 2026-12-07 | 100 | 81 | `identity` US-01 – US-05 merged (16 SP) |
| 2026-12-09 | 70 | 58 | US-07, US-08, US-11, US-12, US-18, US-38, US-39, US-40, US-49 merged (30 SP; first recorded as 67 because of an addition error, corrected at sprint close). US-29 is merged (#324, #344) but counted when #79 closes (tank capacity from `vehicle`). `reservation` / `carpool` (US-19 – US-24) and `handover` (US-26, US-27) are in open PRs waiting for review or dependencies |
| 2026-12-11 | 44 | 35 | US-14, US-15, US-20, US-29 (#79 closed with #353), US-42, US-43, US-47 merged (26 SP) |
| 2026-12-13 | 18 | 12 | US-19, US-21, US-23, US-24, US-26, US-41 merged (26 SP) |
| 2026-12-14 | 0 | 0 | US-13, US-27, US-46, US-48 merged (18 SP). All 31 stories in `develop` |

## 6. Working rules agreed from the Sprint 2 retrospective

- Open story and task issues at the start, under the `Sprint 3` milestone.
- One story, one small PR; unit tests come in the same PR, never at the end.
- Edge cases and validation rules are agreed with the backend owner and QA before coding.
- The frontend works against the Prism mock in parallel and does not wait for the backend.
- Reviews are requested on the day the PR opens and answered within 24 hours; on backend PRs Ahmet Tarık Orhan is the second reviewer.
- Critical-path stories first; when a dependency is not ready, start against a temporary stub or fake instead of waiting.
- The traceability matrix and documents are updated in the same PR as the code or test they describe, not at the end.
- Report status only with repository evidence (no "Done" without a merged PR).

## 7. Sprint 2 retrospective

Collected asynchronously on WhatsApp, 2026-12-04 – 12-07.

| Member | Went well | Was hard | Change in Sprint 3 |
|---|---|---|---|
| Ahmet Tarık Orhan | Reservation and carpool document delivered (#297, #296 closed); reviewed and approved #289 and #291 | No commit, PR or review until mid-sprint; "Prism mock" was reported as Done before the evidence existed; work squeezed into the end | Open stories and tasks at the start; build reservation and recommendation once identity, vehicle/maintenance and CI are ready, carpool last; deliver unit tests with each PR |
| Ahmet Can Vurmaz | Backlog, SRS, traceability matrix and use case diagram aligned with the API contract; licence renewal and reporting rules clarified without breaking the structure; NFR approvals and Sprint 3 MoSCoW scope fixed | Edge-case rules (licence renewal) found late; missing test IDs, US-36 AC fix and NFR approvals all squeezed before the merge, which increased PR traffic | Agree validation and edge-case rules with backend and QA before development starts; update the traceability matrix and documents in the same development or test PR, not at the end of the sprint |
| Mustafa Düşünceli | Figma delivered as a public link with screenshots in the repository; every screen linked to a story; the review found four issues, fixed the same day; screens consistent with the OpenAPI contract | Sprint 2 issue opened late, most work in the last two days; merge delayed by the code-owner review | Start on day one; one small PR per story; run the frontend against the Prism mock in parallel with the backend |
| Abdullah Tecimen | Sprint 2 was calm because most of the work was done in Sprint 1 | Nothing in particular | Better coordination in Sprint 3 |
| Ali Eren Kurt | All four deliverables on time and the `sprint-2` tag set; C4, UML, ER and ADRs complete; API contract frozen as v1.0; review pairs kept the documents consistent | Two weeks without work, everything squeezed into the last four days; PRs piled up at the end, conflicts, approvals queued on him | Start on day one with small, frequent PRs; review within 24 hours, Ahmet Tarık second reviewer on backend PRs; critical-path stories first, start with a temporary stub when a dependency is not ready |
| Deniz Alp Oniki | | | |
| Mehmet Umut Oğuzcan | Plan, milestone, stand-ups and the final report kept the four-day sprint traceable; `TripCompletedEvent` contract agreed with the Architect in one review round; the Figma review on #292 led to four fixes the same day | The sprint started two weeks late (IMP-06); several PRs depended on one code owner and waited; stand-up answers came in late | Stand-up every second day with the burndown updated each time; start the `handover` code early against fakes of `reservation`, `vehicle` and `maintenance`; follow review requests the same day |

## 8. Meetings

| Meeting | When | Where |
|---|---|---|
| Sprint 2 retrospective | 2026-12-04 – 12-07 (async) | WhatsApp |
| Sprint 3 planning | 2026-12-04 – 12-07 (async) | WhatsApp |
| Stand-up | Every second day (async allowed) | WhatsApp |
| Demo rehearsal 1 | 2026-12-13 | Micup |

### Stand-up records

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

### Stand-up · 2026-12-09
Present (async, WhatsApp, 2026-12-08 – 12-09): all seven members · Absent: —

| Member | Done since last stand-up | Next | Blocker |
|---|---|---|---|
| Ahmet Can Vurmaz | `identity` US-01 – US-05 merged (#317 – #321), review fixes done (last one: time zone in #321); PO documentation PR #322 approved (not merged yet) | Support the frontend on the identity endpoints when it moves to the real API on 12-12; prepare the 12-13 rehearsal and the Sprint 3 PO acceptance check | None |
| Mehmet Umut Oğuzcan | Sprint 3 plan merged (#328); T-26.1 checklist templates (#329) and T-26.3 / T-27.2 validation rules and km limit (#330) merged; T-26.2 pickup endpoint opened (#352, updated with the `vehicle` functions agreed with the Architect); reviewed #342 and the `domain_events.md` change in #347 | T-27.1 return endpoint, T-27.2 `tripKm` / `kmLimitExceeded` in the response, T-27.3 `TripCompletedEvent` | #352 must wait for `reservation` `get_reservation` / `activate_reservation` and `vehicle` `change_vehicle_status` / `update_odometer`; it would return 500 if merged earlier |
| Ali Eren Kurt | Merged #326 (commit before response), #346 (initial Alembic migration), #347 (US-07), #349 (US-08), #350 (US-11), #351 (US-12); 16 linked issues closed; approved #329, #330; reviewed #332 – #338, #340 – #342, #322, #344 | US-14 and US-15 today; US-13 return evaluation; `change_vehicle_status` and `update_odometer` in `vehicle/api.py` for handover; review Ahmet Tarık's fixes | US-13 needs the return endpoint (US-27) and `TripCompletedEvent` |
| Abdullah Tecimen | US-29 fuel receipt merged (#324, 16 tests); CI test and 50% coverage job merged (#331); recorded-by name from `identity` merged (#344); per-module coverage report shared (#226, about 97%); #211, #212, #224, #225 closed | Tank capacity from `vehicle/api.py` `get_tank_capacity_liters` instead of the fixed 90 L (PR today, review: Ali Eren); rest of #223 (coverage settings, README); end-to-end demo flow test for the 12-13 rehearsal | None. #210 closes with the shared migration |
| Deniz Alp Oniki | Backend Dockerfile and Compose (#340), now with `alembic.ini`, `migrations/` and `scripts/` in the image and `alembic upgrade head` on start; Compose Smoke green, schema and default maintenance rules verified; demo users plus vehicle, maintenance and location seed data (#341); CI, coverage gate and branch protection checked (#342); Sprint 3 entry in `CONTRIBUTIONS.md`; code owner reviews of #310 and #339 | Frontend and backend together in Compose; runtime check of the seed; get #340 – #342 reviewed and merged | Seed runtime check still open |
| Ahmet Tarık Orhan | Merged #323 (US-18); reviewed and approved #344, #341, #346; `list_vehicles` stub in #332 aligned with the real `vehicle/api.py`; #332 and #333 updated with `develop` and conflicts resolved; shared the `reservation/api.py` signatures for handover | Merge #332 → #336 in order after review; add `get_reservation`, `activate_reservation`, `complete_reservation` in a small PR (12-10) | Ill on 12-09; #332 – #336 wait for review |
| Mustafa Düşünceli | #310 frontend skeleton and Frontend CI, #339 US-38 login, #343 US-39 vehicle status cards, #348 US-40 trip request → recommendation → reservation merged; reviewed #323; 3 of 6 frontend stories done, 48 tests, coverage about 99% | US-42 pickup and return checklist (S6 – S8b), US-43 maintenance alerts and calendar (M1 – M3), US-41 my reservations and shared rides (S5); move from the Prism mock to the real API on 12-12 | None for coding (Prism). The real API needs #332, #333 (`reservation`), #341 (demo accounts) and #340 (Compose) in `develop` |

### Stand-up · 2026-12-11
No stand-up was collected on 2026-12-11; no pull request was merged between 2026-12-11 08:25 and 2026-12-13 20:24.

### Stand-up · 2026-12-13 – 12-14 (final)
Present (async, WhatsApp): all seven members · Absent: —

| Member | Done since last stand-up | Next | Blocker |
|---|---|---|---|
| Ahmet Can Vurmaz | `identity` and PO documentation merged (#317 – #322); approved #357; demo scenario step 2 licence class set to D1 (#367) | Final release: PO acceptance and backlog | None |
| Mehmet Umut Oğuzcan | Pickup endpoint merged (#352); return endpoint with `TripCompletedEvent`, maintenance evaluation and final vehicle status merged (#366), US-26 and US-27 done; reviewed #355, #356, #358, #359 | Final report, contributions, release checklist; Final release: US-28 damage reports | None |
| Ali Eren Kurt | `vehicle` and `maintenance` merged (#347, #349, #350, #351, #355, #356); #326, #346; `domain_events.md` v0.3; reviews across the team | Close US-13 now that #366 is merged; Final: US-09, US-10, US-16, US-17 | None (US-13 waited for #366) |
| Abdullah Tecimen | US-29 (#324, #344, #353, #363) and US-49 (#331, #354) merged, total coverage about 97.5%; #210 – #212, #223 – #226 closed; pickup checked on PostgreSQL (7/7); demo rehearsal check on 12-13 | Final: US-50 (end-to-end demo test), US-51 (API integration tests on PostgreSQL), US-30 – US-32 | None for Sprint 3 |
| Deniz Alp Oniki | #340 synced with `develop` and merged; #341 merged with vehicles, locations, maintenance and demo users; #342 ready and merged | Final integration check; `develop` → `main`, tag `v0.3.0-mvp` | Waited for the remaining PRs |
| Ahmet Tarık Orhan | US-18 – US-21, US-23, US-24 merged (#323, #332 – #336); facade for handover (#358); US-22 (#337) and US-25 (#338) merged ahead of the Final release | Final release stories | None |
| Mustafa Düşünceli | US-44 fuel form (#361), US-41 ride matches and my reservations (#362), service rule fallback (#364) merged; reviewed #335, #336; reservation and ride flow tested end to end on the real backend | Final: fuel history (#117), reports dashboard (US-45, #118) | None (pickup and return waited for #352 and #366) |

## 8a. Sprint review (2026-12-14, written by the Scrum Master from repository evidence)

- **Increment:** all 31 Must stories of the Sprint 3 scope are in `develop`; the backend has 400+ tests with about 97.5% coverage; architecture tests (import-linter) pass; Docker Compose starts the stack with migrations and seed data.
- **Demo journey:** rehearsal on 2026-12-13 (Micup) ran the steps that were in `develop`; Mustafa ran recommendation → reservation → list → match → join against the real backend. Pickup and return (steps 4 – 5) were merged afterwards (#352 on 12-13, #366 on 12-14); they are covered by an end-to-end test through the real modules: 570 km trip, `kmLimitExceeded`, `OIL_CHANGE` DUE alert, vehicle `IN_MAINTENANCE` (#366) and by Abdullah's PostgreSQL check of pickup.
- **Not done in Sprint 3:** nothing from the committed scope. Final release items are listed in §4a.
- **Process:** most work landed in the last two days again (burndown above the ideal line from 12-07 to 12-13); review waiting on one code owner was the main delay (IMP-07). The Sprint 3 retrospective is collected at the start of the Final sprint, as for Sprint 2.

## 9. Risks

| Risk | Impact | Response |
|---|---|---|
| `vehicle` and `maintenance` not started on 2026-12-07 | Blocks reservation (US-12) and handover (US-13); demo journey cannot run | First priority for D0–D2; other modules code against the `api.py` facades and fakes in tests meanwhile |
| CI does not run tests yet (only OpenAPI lint) | Coverage ≥ 50% cannot be shown on PRs | Test + coverage job in GitHub Actions by 2026-12-09 |
| Ten days of inactivity after Sprint 2 again; only eight days left | Work squeezes into the last days | Stand-up every second day; burndown updated at each stand-up |
| `reservation` functions for handover (`get_reservation`, `activate_reservation`, `complete_reservation`) and `vehicle` status and odometer functions not in `develop` (2026-12-09) | Pickup (#352) and return cannot run on the real API; demo steps 4 – 5 break | Ahmet Tarık Orhan and Ali Eren Kurt add them on 12-10; #352 merges after them; handover tests use fakes meanwhile |
| Most backend PRs wait for one code owner (Ali Eren Kurt) | 9 SP behind the ideal line on 12-09 although most remaining PRs are ready | Review requests answered within 24 hours; second reviewer on backend PRs; discussed at the 12-09 stand-up |
| Frontend and backend meet late | Demo breaks on integration | Frontend against Prism until 2026-12-11, real API on 2026-12-12; rehearsal on 2026-12-13 |

## 10. Submission checklist

- [x] Demo journey covered end to end: steps 1 – 3 on the real backend (rehearsal, 12-13), steps 4 – 5 by the end-to-end test in #366; full run on `docker compose up` to repeat on `main` after the tag
- [x] CI runs build + tests on every PR; coverage report visible and ≥ 50% (#331, about 97.5%)
- [x] Architecture tests (import-linter) green
- [x] `docker compose up` starts the stack (#340, Compose Smoke)
- [x] `CONTRIBUTIONS.md` updated with Sprint 3 work
- [x] `v0.3.0-mvp` tag on `main` (#369, 2026-12-14)
- [ ] ZIP and repository link uploaded on Teams
