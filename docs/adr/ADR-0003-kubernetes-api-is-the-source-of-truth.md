# ADR-0003 — The Kubernetes API is the console's only source of truth; no database

**Status:** accepted · **Date:** 2026-12-08 (accepted 2026-12-09)

## Context

Function apps on Kubernetes are a container Deployment, usually with a KEDA `ScaledObject` and a Secret for settings, as created by `func kubernetes deploy` ([Azure Functions on Kubernetes with KEDA](https://learn.microsoft.com/en-us/azure/azure-functions/functions-kubernetes-keda)). Teams deploy them with their own pipelines, not through the console (out of scope in [PRD-000](../prd/PRD-000-product-overview.md)). The console needs to list them (P001-C02) and must show only what each user may see ([ADR-0002](ADR-0002-act-as-the-signed-in-user.md)).

## Decision

- The console reads everything from the Kubernetes API at request time, as the user; it stores no copy of apps, settings or logs, and has no database.
- A Function app is a Deployment labelled `functions-console/app: "<app name>"`; its scaling is the KEDA `ScaledObject` targeting it. The label is the contract between the teams' deployments and the console.
- History the cluster does not keep (logs of deleted instances, usage, cost) comes from Azure Monitor (M4), not from the console.

## Why hard to reverse

The label is a contract with every team that deploys an app; changing it means changing every deployment. Adding a database later means a store to provision, secure and migrate, and a second place where permissions must be enforced.

## Consequences

- No stale data and no copy of anything sensitive; permissions are enforced by the cluster on every read.
- Deployment history (P002-C04) is limited to what the cluster keeps (Deployment revisions).
- Each page view costs API server calls; the sample's scale (a few apps) is far from any limit, measured in M1.
- Teams must add the label; apps without it are not shown (P001-C02-AC4).

## Alternatives

| Option | Why not |
|---|---|
| Detect Function apps by image name (`mcr.microsoft.com/azure-functions/...`) | Custom base images are common; guesses would show or hide the wrong apps |
| A database caching the cluster's state | A second permission model and stale data, for no need at this scale |
| A Kubernetes custom resource for Function apps | Requires an operator and a migration of existing deployments |
