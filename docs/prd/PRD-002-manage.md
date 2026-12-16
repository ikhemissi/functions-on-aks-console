# PRD-002 — Manage: restart, scale, settings, deployment history

**Status:** delivered (2026-12-16) · **Capabilities:** [PRD-002-manage-capabilities.md](PRD-002-manage-capabilities.md)

## Goal

A developer with the operator role makes the everyday changes Kudu and the App Service portal allow (restart, scale, edit a setting) and sees what was deployed when, without `kubectl`. Every change is made as the user and is visible in the cluster's audit log.

## Users

| User | What they need from this milestone |
|---|---|
| App developer | Restart and reconfigure their own app |
| On-call engineer | Restart or scale out quickly during an incident |
| Platform operator | Changes made only by people with the operator role, and traceable |

## Prerequisites

M1 delivered; the operator role exists (ADR-0002); [ADR-0006](../adr/ADR-0006-console-owned-settings.md) accepted; the sample apps opt in to console settings.

## Delivery plan

| # | Capability | Change | Status |
|---|---|---|---|
| 1 | P002-C01 — Restart an app | `m2-manage-function-apps` | delivered |
| 2 | P002-C02 — Change scaling limits | `m2-manage-function-apps` | delivered |
| 3 | P002-C03 — Edit settings | `m2-manage-function-apps` | delivered |
| 4 | P002-C04 — Deployment history | `m2-manage-function-apps` | delivered |

## Demo

Restart `orders-api` while orders keep coming, with no failed order; raise `invoice-worker`'s maximum to 20; add a setting, see the app restart with it, deploy the app again and see the setting kept; show the history with the restart as its own entry; show the same buttons disabled for a reader, and the restart in the audit log under the operator's name.

## Out of scope

Deploying a new image (stays with pipelines), rollback to an earlier image (open decision in P002-C04).
