# PRD-001 — See: the Function apps of a cluster, their state and logs

**Status:** delivered (2026-12-11) · **Capabilities:** [PRD-001-see-capabilities.md](PRD-001-see-capabilities.md)

## Goal

A developer signs in and sees, without `kubectl`, the Function apps they are allowed to see on the cluster: their state, how they scale, their live logs and their settings. Nothing can be changed yet, so the milestone is safe to hand to every developer; it also gives the sample its cluster and its three apps.

## Users

| User | What they need from this milestone |
|---|---|
| App developer | Status, logs and settings of their own apps |
| Platform operator | Every app in one place; rights given through Entra roles, not kubeconfig files |
| On-call engineer | Which app is failing and why, from one page |

## Prerequisites

- An Entra tenant where the deployer can register an application and assign roles on an AKS cluster.
- Decisions [ADR-0001](../adr/ADR-0001-web-console-in-the-cluster.md) to [ADR-0004](../adr/ADR-0004-python-fastapi-backend.md) accepted.

## Delivery plan

| # | Capability | Change | Status |
|---|---|---|---|
| 1 | P001-C06 — Sample cluster and apps | `m1-see-function-apps` | delivered |
| 2 | P001-C01 — Sign in and see only what my roles allow | `m1-see-function-apps` | delivered |
| 3 | P001-C02 — List of Function apps and their status | `m1-see-function-apps` | delivered |
| 4 | P001-C03 — Instances and scaling | `m1-see-function-apps` | delivered |
| 5 | P001-C04 — Live logs | `m1-see-function-apps` | delivered |
| 6 | P001-C05 — Settings, read-only | `m1-see-function-apps` | delivered |

## Demo

1. Sign in as the developer of `orders-api`: only the apps of their namespace are listed, with their state.
2. Open `invoice-worker`: zero instances; send ten queue messages and watch KEDA add instances.
3. Stream its logs while the messages are processed.
4. Open its settings: names and plain values, secret values masked.
5. Sign in as a user without a role: an empty list and an explanation, no error page.

## Out of scope

Any change to an app (M2), shells and files (M3), history beyond the logs of running instances and the workbook (M4).
