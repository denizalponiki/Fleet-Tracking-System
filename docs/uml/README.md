# Fleet Tracking System (FTS) · UML Models

| | |
|---|---|
| Course | SENG 321 Software Engineering · Sprint 2, deliverable 4 |
| Responsible / Accountable | Ali Eren Kurt, Lead Software Architect & Technical Lead |
| Version | 1.0 · Sprint 2 · 2026-11-21 |
| Related | [`../c4/README.md`](../c4/README.md) (C4 levels 1–3), [`openapi.yaml`](../openapi.yaml), [`system_vision.md`](../system_vision.md) |

All diagrams are Mermaid, so GitHub renders them and changes show in the diff.

| Diagram | File | What it shows |
|---|---|---|
| Use case | [`use_case_diagram.md`](use_case_diagram.md) | Actors, use cases UC-01 – UC-37 (= US-01 – US-37), «include» / «extend», catalogue with endpoints |
| Class | [`class_diagram.md`](class_diagram.md) | Domain classes per module, attributes, rule-carrying operations, multiplicities |
| Sequence | [`sequence_diagrams.md`](sequence_diagrams.md) | SD-1 login to SD-7 service record: the full jury demo flow |
| State | [`state_diagrams.md`](state_diagrams.md) | Vehicle status, reservation status, maintenance alert, rule evaluation |
| Deployment | [`deployment_diagram.md`](deployment_diagram.md) | Docker Compose runtime nodes and the CI pipeline |
| ER / database schema | [`er_diagram.md`](er_diagram.md) | Tables, keys, constraints and indexes for PostgreSQL |
