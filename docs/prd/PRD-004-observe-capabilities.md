# PRD-004 — Observe: capabilities

**Planned** on 2026-12-17 (OpenSpec change `m4-observe-function-apps`). Identifiers are stable: never renumber (see [README](README.md)).

## P004-C01 — Usage per app

**Outcome:** a user sees each app's executions, durations and instances over time.

- **P004-C01-US1:** As an app developer, I want my app's executions and durations per function so that I see its load and its slow functions.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | The sample apps running for a day | The workbook is opened on `invoice-worker` | Executions and p50/p95 duration per function per hour, and instance count over time |

## P004-C02 — Errors per app

**Outcome:** a user sees each app's failures and their causes.

- **P004-C02-US1:** As an on-call engineer, I want failures grouped by message so that I see the main cause first.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `invoice-worker` fed 5 malformed messages | The workbook is opened | Their failed executions (5 attempts each before the poison queue, V29), grouped by message, linking to a trace |
| AC2 | An instance restarted after a crash | The workbook is opened | The restart is shown with its reason |

## P004-C03 — Cost per app

**Outcome:** a cost owner sees what each app costs.

- **P004-C03-US1:** As a cost owner, I want the cost of each app per day so that I charge it back to its team.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | The sample running for a few full days | The workbook is opened | The cost per app per day; their sum and the shared part match Cost Management for the cluster within 10 % |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| How cost is split between apps | Decided: the cluster's cost split by each app's share of requested CPU and memory, the rest shared (D44); the AKS cost analysis add-on would need the Standard tier | Owner, 2026-12-17 |
