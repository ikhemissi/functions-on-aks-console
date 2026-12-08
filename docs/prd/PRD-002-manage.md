# PRD-002 — Manage: restart, scale, settings, deployment history

**Status:** draft · **Capabilities:** [PRD-002-manage-capabilities.md](PRD-002-manage-capabilities.md)

## Goal

A developer with the operator role makes the everyday changes Kudu and the App Service portal allow (restart, scale, edit a setting) and sees what was deployed when, without `kubectl`. Every change is made as the user and is visible in the cluster's audit log.

## Users

| User | What they need from this milestone |
|---|---|
| App developer | Restart and reconfigure their own app |
| On-call engineer | Restart or scale out quickly during an incident |
| Platform operator | Changes made only by people with the operator role, and traceable |

## Prerequisites

M1 delivered; the operator role defined (P001-C01 open decision).

## Delivery plan

| # | Capability | Change | Status |
|---|---|---|---|
| 1 | P002-C01 — Restart an app | `m2-manage-function-apps` | planned |
| 2 | P002-C02 — Change scaling limits | `m2-manage-function-apps` | planned |
| 3 | P002-C03 — Edit settings | `m2-manage-function-apps` | planned |
| 4 | P002-C04 — Deployment history | `m2-manage-function-apps` | planned |

## Demo

Restart `orders-api` with no failed request; raise `invoice-worker`'s maximum to 20; change a setting and see the new value in the logs; show the history of image changes; show the same buttons disabled for a reader.

## Out of scope

Deploying a new image (stays with pipelines), rollback to an earlier image (open decision in P002-C04).
