# observability-workbook Specification

## Purpose
An Azure Monitor workbook, opened from the console on an app, shows its usage per function, its errors and restarts, and its share of the cluster's cost by requested CPU and memory (P004-C01 to C03, D44, D45, D54, D58).

## Requirements

### Requirement: Usage per app
The workbook SHALL show, for a chosen app and time range, its executions and p50 and p95 durations per function per hour, and its instance count over time (P004-C01-AC1).

#### Scenario: invoice-worker over a day
- **WHEN** the workbook is opened on `invoice-worker` after a day of sample traffic
- **THEN** it shows executions and p50/p95 durations of `invoice_order` per hour, and the instances KEDA started and stopped

### Requirement: Errors per app
The workbook SHALL group an app's failures by exception message, most frequent first, each group linking to a trace, and list the app's restarts with their reason (P004-C02-AC1, AC2).

#### Scenario: Malformed messages
- **WHEN** `invoice-worker` was fed 5 malformed messages
- **THEN** the workbook shows one group with the message, 25 failed executions (5 attempts per message before the poison queue), and a link to one of their traces

### Requirement: Cost per app
The workbook SHALL show each app's cost per day: the cluster's cost from Cost Management, split by each app's share of requested CPU and memory over the day, with the rest shown as shared (P004-C03-AC1, D44).

#### Scenario: A week of the sample
- **WHEN** the sample has run for 7 days and a cost owner opens the cost view
- **THEN** each app's cost per day is shown, and the apps' costs plus the shared part equal the cluster's cost in Cost Management for those days, within 10 %

### Requirement: Opened from the console
When `CONSOLE_OBSERVABILITY_URL` is set, the console's app page SHALL link to it, with `{namespace}` and `{app}` replaced by the app's; when it is not set, no link is shown (P004 demo).

#### Scenario: Link on orders-api
- **WHEN** the setting holds the workbook's URL and a user opens `orders-api`
- **THEN** the page shows "Usage, errors and cost" linking to the workbook with `orders-api` filled in
