# PRD-004 — Observe: usage, errors and cost per app

**Status:** delivered (2026-12-23) · **Capabilities:** [PRD-004-observe-capabilities.md](PRD-004-observe-capabilities.md)

## Goal

A cost owner and the teams see, per Function app, how much it is used, how often it fails and what it costs, in one Azure Monitor workbook opened from the console.

## Users

| User | What they need from this milestone |
|---|---|
| Cost owner | Cost per app, by day and month |
| App developer | Executions, durations and failures of their app over time |
| Platform operator | Which apps drive the cluster's size and cost |

## Prerequisites

M1 delivered; monitoring of the cluster and the apps in place (the sample's monitoring part).

## Delivery plan

| # | Capability | Change | Status |
|---|---|---|---|
| 1 | P004-C01 — Usage per app | `m4-observe-function-apps` | delivered |
| 2 | P004-C02 — Errors per app | `m4-observe-function-apps` | delivered |
| 3 | P004-C03 — Cost per app | `m4-observe-function-apps` | delivered |

## Demo

From an app's page in the console, open the workbook on that app: executions and durations of the last 24 hours, the failures with their messages, and the cost of the last 7 days next to the cluster's total.

## Out of scope

Alerts and budgets (the workbook links to where they are set).
