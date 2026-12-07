# FleetSync · Sprint 3 Plan and Report · MVP and CI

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

## 5. Burndown

Remaining story points of the 116 SP Sprint 3 scope, counted from merged PRs. Updated at every stand-up.

| Date | Remaining SP | Ideal | Note |
|---|---|---|---|
| 2026-12-04 | 116 | 116 | Sprint 3 starts (planning message) |
| 2026-12-07 | 100 | 81 | `identity` US-01 – US-05 merged (16 SP) |
| 2026-12-09 | | 58 | |
| 2026-12-11 | | 35 | |
| 2026-12-13 | | 12 | |
| 2026-12-14 | | 0 | Submission |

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
| Sprint 3 planning | | |
| Stand-up | Every second day (async allowed) | WhatsApp |
| Demo rehearsal 1 | 2026-12-13 | Micup |

### Stand-up records

<!-- Copy this block for every stand-up. Write only what was actually said. -->

### Stand-up · YYYY-MM-DD
Present: …  · Absent: …

| Member | Done since last stand-up | Next | Blocker |
|---|---|---|---|
| Ahmet Can Vurmaz | | | |
| Mehmet Umut Oğuzcan | Plan, milestone, stand-ups and the final report kept the four-day sprint traceable; `TripCompletedEvent` contract agreed with the Architect in one review round; the Figma review on #292 led to four fixes the same day | The sprint started two weeks late (IMP-06); several PRs depended on one code owner and waited; stand-up answers came in late | Stand-up every second day with the burndown updated each time; start the `handover` code early against fakes of `reservation`, `vehicle` and `maintenance`; follow review requests the same day |
| Ali Eren Kurt | All four deliverables on time and the `sprint-2` tag set; C4, UML, ER and ADRs complete; API contract frozen as v1.0; review pairs kept the documents consistent | Two weeks without work, everything squeezed into the last four days; PRs piled up at the end, conflicts, approvals queued on him | Start on day one with small, frequent PRs; review within 24 hours, Ahmet Tarık second reviewer on backend PRs; critical-path stories first, start with a temporary stub when a dependency is not ready |
| Abdullah Tecimen | | | |
| Deniz Alp Oniki | | | |
| Ahmet Tarık Orhan | | | |
| Mustafa Düşünceli | | | |

## 9. Risks

| Risk | Impact | Response |
|---|---|---|
| `vehicle` and `maintenance` not started on 2026-12-07 | Blocks reservation (US-12) and handover (US-13); demo journey cannot run | First priority for D0–D2; other modules code against the `api.py` facades and fakes in tests meanwhile |
| CI does not run tests yet (only OpenAPI lint) | Coverage ≥ 50% cannot be shown on PRs | Test + coverage job in GitHub Actions by 2026-12-09 |
| Ten days of inactivity after Sprint 2 again; only eight days left | Work squeezes into the last days | Stand-up every second day; burndown updated at each stand-up |
| Frontend and backend meet late | Demo breaks on integration | Frontend against Prism until 2026-12-11, real API on 2026-12-12; rehearsal on 2026-12-13 |

## 10. Submission checklist

- [ ] Demo journey runs end to end on the seed data (06 FS 101 blocked, 06 FS 102 recommended, maintenance on return)
- [ ] CI runs build + tests on every PR; coverage report visible and ≥ 50%
- [ ] Architecture tests (import-linter) green
- [ ] `docker compose up` starts the stack
- [ ] `CONTRIBUTIONS.md` updated with Sprint 3 work
- [ ] `v0.3.0-mvp` tag on `main`
- [ ] ZIP and repository link uploaded on Teams
