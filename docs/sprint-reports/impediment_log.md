# Fleet Tracking System (FTS) · Impediment Log

> Owner: Mehmet Umut Oğuzcan (Scrum Master). Updated at every stand-up. Closed items stay in the table.
> An impediment is anything that blocks or slows the team and cannot be solved by the person alone.

| ID | Opened | Impediment | Impact | Owner | Action | Status | Resolved |
|---|---|---|---|---|---|---|---|
| IMP-01 | 2026-11-02 | `docs/raci_matrix.md` was deleted from `develop` (PR #19) and not restored. | Sprint 1 deliverable missing; `docs/README.md` links to a missing file. | Mehmet Umut Oğuzcan | Restore the revised file through a PR. | Closed | 2026-11-02 |
| IMP-02 | 2026-11-02 | GitHub usernames of 5 members are unknown (`@?` in RACI). | `CODEOWNERS` cannot be activated; required reviews do not work. | Mehmet Umut Oğuzcan | Collect usernames in the team group; fill RACI and CODEOWNERS. | Closed | 2026-11-02 |
| IMP-03 | 2026-11-02 | 3 members have no commit / PR / review yet. | Individual contribution (15 pts) at risk. | Mehmet Umut Oğuzcan | Each member opens at least one issue + PR and reviews one PR before the Sprint 1 submission. | Closed | 2026-11-04 |
| IMP-04 | 2026-11-02 | Files are added with "Add files via upload" and default `<user>-patch-N` branches; several PRs were merged within minutes without review. | Changes are hard to review; history does not show what changed. | Mehmet Umut Oğuzcan, Deniz Alp Oniki | Share `docs/git_flow.md`; enable branch protection (1 approval, no self-approval). | Closed | 2026-11-05 |
| IMP-05 | 2026-11-02 | No `sprint-1` tag yet; `main` contains only the initial commit. | Sprint 1 submission evidence incomplete. | Deniz Alp Oniki | Merge `develop` → `main` through a reviewed PR and tag `sprint-1` before submission. | Closed | 2026-11-05 |
| IMP-06 | 2026-11-21 | No repository activity between 2026-11-06 and 2026-11-21; Sprint 2 not started. | Sprint 2 (20%) runs in four days; individual contribution evidence gaps. | Mehmet Umut Oğuzcan | Compressed plan in `sprint-2.md`: drafts as PRs by 2026-11-22, reviews and merges on 2026-11-23, submission on 2026-11-24. | Closed | 2026-11-23 |
| IMP-07 | 2026-12-08 | Nearly every backend PR waited for one code owner (Ali Eren Kurt); on 2026-12-09, 21 PRs were open and the burndown was above the ideal line although most PRs were ready. Reviews submitted as "Comment" instead of "Approve" did not count. | Merges and integration slipped to 12-13 – 12-14; demo steps 4 – 5 merged on the last day. | Mehmet Umut Oğuzcan | Raised at the 12-09 stand-up; Ahmet Tarık Orhan second reviewer on backend PRs; reviewers reminded to submit "Approve"; merge order agreed in the team group. For the Final release: a second code owner per backend module in `CODEOWNERS`. | Closed | 2026-12-14 |
| IMP-08 | 2026-12-23 | GitHub Codespaces storage quota of the Product Owner was full while #382 was open, so the API types could not be regenerated in a terminal; `docs/openapi.yaml` was edited in the browser and did not parse. | OpenAPI Lint and Frontend CI were red on #382; the merge was delayed by one day. | Ahmet Can Vurmaz | The error was located in the review (Ahmet Tarık Orhan) and by the Scrum Master; the file and `schema.d.ts` were corrected in the web editor, #382 merged with green checks. Unused Codespaces should be deleted. | Closed | 2026-12-24 |

<!-- Add a row:
| IMP-09 | YYYY-MM-DD | what blocks us | what it affects | who solves it | next step | Open / In progress / Closed | YYYY-MM-DD |
-->
