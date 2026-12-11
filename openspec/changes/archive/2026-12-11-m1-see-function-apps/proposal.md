# Proposal

## Why

Developers running Azure Functions on AKS have no Kudu: every look at their app needs `kubectl` and cluster credentials ([PRD-000](../../../docs/prd/PRD-000-product-overview.md)). Milestone 1 ([PRD-001](../../../docs/prd/PRD-001-see.md)) gives them a read-only console, safe to hand to every developer, and gives the sample a cluster with three fictional apps to try it on.

## What Changes

- A sample AKS cluster with KEDA, Azure RBAC for Kubernetes and Workload Identity, and three fictional Function apps (`orders-api`, `invoice-worker`, `nightly-report`), deployed by `azd up`.
- The console: a Python FastAPI web app in the cluster, Entra sign-in, calls to the API server as the user.
- Read-only pages: app list with status, instances and scaling, live and previous logs, settings with secrets masked.
- Two custom Azure roles (*Functions console reader*, *Functions console operator*); M1 uses the reader.

## Capabilities

### New Capabilities

- `console-access`: sign-in and acting as the user on the cluster (P001-C01).
- `app-discovery`: listing Function apps and their status (P001-C02).
- `scaling-view`: instances and KEDA scaling of an app (P001-C03).
- `log-streaming`: live and previous logs of an app's instances (P001-C04).
- `settings-view`: an app's settings, read-only, secrets masked (P001-C05).
- `sample-workloads`: the sample cluster and its three Function apps (P001-C06).

### Modified Capabilities

None.

## Impact

- New: `services/console/` (FastAPI app, front end, Dockerfile, tests), `services/sample-apps/` (three Function apps), Kubernetes manifests, `infra/aks.tf`, `infra/console-identity.tf`, `infra/roles.tf`, an Entra app registration.
- `azure.yaml` gains the console and the sample apps as services; README, verification, demo runbook updated.
