# Product requirements

One PRD per milestone, in two files:

| File | Holds | Never holds |
|---|---|---|
| `PRD-NNN-<slug>.md` | status, goal, users, prerequisites, the ordered delivery plan, the demo, what is out of scope | behaviour details (they are in the capabilities), technical choices |
| `PRD-NNN-<slug>-capabilities.md` | the behaviour, as numbered capabilities: outcome, user stories, acceptance criteria, open decisions | delivery order, technical choices |

`PRD-000-product-overview.md` describes the whole product: the problem, the users, the objectives, the milestones. This sample has no separate business requirements document: PRD-000 plays that role.

## Rules

- **Business language only.** Technology goes to the OpenSpec change's design, hard-to-reverse decisions to [ADRs](../adr/README.md).
- **Stable identifiers.** Capability `P001-C03` is capability 3 of PRD-001; its user stories are `P001-C03-US1`, `P001-C03-US2`. Never renumber: retire an identifier (mark it *withdrawn*) and add a new one.
- **Link, don't copy.** OpenSpec proposals, specs and tasks cite capability identifiers instead of restating requirements.
- **Acceptance criteria are checkable:** Given / When / Then, with the data and the expected figures.
- **Open decisions** are listed with a proposed default and who decides; close them before the milestone is planned.

Start from [TEMPLATE.md](TEMPLATE.md) and [TEMPLATE-capabilities.md](TEMPLATE-capabilities.md).

## Index

| PRD | Milestone | Status |
|---|---|---|
| [PRD-000](PRD-000-product-overview.md) | Product overview: problem, users, objectives, milestones | draft |
| [PRD-001](PRD-001-see.md) | M1 See | delivered |
| [PRD-002](PRD-002-manage.md) | M2 Manage | delivered |
| [PRD-003](PRD-003-debug.md) | M3 Debug | delivered |
| [PRD-004](PRD-004-observe.md) | M4 Observe | delivered |
| [PRD-005](PRD-005-design.md) | M5 Design | delivered |
