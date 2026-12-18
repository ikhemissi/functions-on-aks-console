# PRD-000 — Product overview

**Status:** draft · **Date:** 2026-12-08

This document holds the business need of the whole product (it plays the role of a business requirements document); each milestone's PRD holds its plan and capabilities.

## Problem

Teams that run Azure Functions on App Service use Kudu (the advanced tools site) to see their apps, stream logs, read settings, restart and open a debug console. When the same Function apps run as containers on Azure Kubernetes Service (AKS), scaled by KEDA, there is no equivalent: each task needs `kubectl`, knowledge of Kubernetes objects and cluster-wide credentials. Developers who know Functions but not Kubernetes depend on the platform team for every look at their own app.

## Users

| User | Who they are | What they need |
|---|---|---|
| App developer | Writes and owns one or a few Function apps; knows Functions, not Kubernetes | See and debug their own apps without `kubectl`, within the rights they already have |
| Platform operator | Runs the AKS cluster for several teams | Give developers self-service without handing out cluster-admin rights; see every app in one place |
| On-call engineer | Responds to incidents at any hour | From one page: which app is failing, its logs, its scaling, a restart |
| Cost owner | Pays for the cluster | Usage, errors and cost per Function app |

## Objectives and success measures

| # | Objective | Measured by |
|---|---|---|
| O1 | A developer finds an app's status and logs without `kubectl` | From sign-in to the live logs of a chosen app in under 1 minute, in the demo |
| O2 | The console never widens anybody's rights | Every action runs as the signed-in user; a user without a role sees nothing and can do nothing (checked per role) |
| O3 | The common Kudu tasks are covered | Each task of the Kudu comparison table (PRD-001 to PRD-004) is either delivered or listed as out of scope with a reason |
| O4 | Usage, errors and cost are visible per app | The workbook shows the three for each sample app, cost matching Cost Management within 10 % |
| O5 | Anyone can deploy the sample | `azd up` from a clean clone ends with the console and its sample apps running, following the README only |

## Constraints

- **Public sample:** fictional scenario and data, no tenant identifiers, neutral wording ([AGENTS.md](../../AGENTS.md)).
- **Identity only:** Microsoft Entra ID for people, managed and workload identities for services; no keys, passwords or connection strings.
- **Private only:** nothing has a public endpoint; the cluster, its apps and the console are reached from inside the company's network ([ADR-0005](../adr/ADR-0005-private-only.md)).
- **Deployed with azd and Terraform**, one Terraform root; default region `francecentral`.
- **Small and readable:** a reader understands the console's code in an afternoon.

## Scenario

Tailwind Traders (a fictional company) runs three Function apps on one AKS cluster: `orders-api` (HTTP), `invoice-worker` (queue-triggered, scaled by KEDA to zero) and `nightly-report` (timer). Two developers and one platform operator use the console.

## Milestones

| Milestone | PRD | Delivers | Status |
|---|---|---|---|
| M1 See | [PRD-001](PRD-001-see.md) | Sign-in, the list of Function apps, status, scaling, live logs, settings (read-only), the sample cluster | delivered |
| M2 Manage | [PRD-002](PRD-002-manage.md) | Restart, scale, edit settings, deployment history | delivered |
| M3 Debug | [PRD-003](PRD-003-debug.md) | A console into a running instance, a file browser, environment and processes | delivered |
| M4 Observe | [PRD-004](PRD-004-observe.md) | An Azure Monitor workbook: usage, errors and cost per app | planned |
| M5 Design | [PRD-005](PRD-005-design.md) | A Material 3-inspired, ergonomic console: summary, tabs, dialogs, snackbars, terminal-like console, log filters, dark mode | planned |

## Kudu comparison

What the console offers for each Kudu task ([Kudu service overview](https://learn.microsoft.com/en-us/azure/app-service/resources-kudu)).

| Kudu task | Console | Milestone |
|---|---|---|
| Environment, app settings | Settings and environment of an app, secrets masked | M1 (read), M2 (edit) |
| Log stream | Live logs of every instance of an app | M1 |
| Process explorer | Processes of an instance | M3 |
| Debug console (Bash/CMD) | A shell in a running instance | M3 |
| File browser | Browse and download files of an instance | M3 |
| Restart | Rolling restart | M2 |
| Deployment history (ZIP, Git) | Image and revision history; the console does not deploy code | M2 |
| Site extensions | Out of scope: not applicable to containers | — |

## Out of scope

- Deploying code: deployments stay with the teams' pipelines.
- Function apps not running on Kubernetes (App Service, Container Apps, Flex Consumption).
- Managing the cluster itself (nodes, upgrades, add-ons).
- Multi-cluster views: one console per cluster.
