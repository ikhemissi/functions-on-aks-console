# ADR-0006 — Settings edited in the console live in a ConfigMap the console owns

**Status:** accepted · **Date:** 2026-12-11

## Context

Milestone 2 lets an operator change an app's settings (P002-C03), as App Service's app settings do. The teams' pipelines own each app's Deployment (`azd deploy` in the sample; `kubectl apply`, Helm or GitOps at a company). A value the console writes into the Deployment is either reverted by the next deploy, when the pipeline sets it, or kept without anyone knowing, when the pipeline doesn't set it (`kubectl apply` leaves fields it did not set; seen on 2026-12-11, AGENTS.md pitfalls). Settings from Secrets stay read-only (PRD-002 decision).

## Decision

- **One ConfigMap per app, owned by the console:** `<app>-console-settings`, in the app's namespace. The console creates it on the first edit and reads and writes only that object. Pipelines never manage it.
- **The app opts in from its own manifest:** the Deployment's first container references the ConfigMap with `envFrom` and `optional: true`. Without that reference, the console shows the settings read-only and says which line to add. The sample apps opt in.
- **The pipeline's own values win:** in Kubernetes, `env` entries override `envFrom`. The console therefore refuses to add a name the Deployment already sets, and shows those settings read-only with "set by the deployment". Secret-backed settings are always read-only.
- **A change applies at the next restart:** saving asks for confirmation, then writes the ConfigMap and restarts the app (P002-C01's rolling restart).

## Why hard to reverse

The ConfigMap's name and the `envFrom` reference become a contract with every team's manifests. Moving edited settings elsewhere later, back into the Deployment or to App Configuration, means changing every app's manifest and migrating the values operators have set.

## Consequences

- Console edits survive deploys, and a deploy never overwrites them.
- Each team chooses whether its app can be configured from the console, with one optional line in its manifest.
- Two places hold an app's settings: the pipeline's (`env`) and the console's (the ConfigMap). The settings page shows both, each with its source.
- The operator role needs `configmaps/write`, which it already has ([ADR-0002](ADR-0002-act-as-the-signed-in-user.md)).

## Alternatives

| Option | Why not |
|---|---|
| Edit the Deployment's `env` | Reverted or silently kept by the next deploy, depending on the pipeline |
| A ConfigMap the pipeline also manages | Both writers fight over the same object |
| Azure App Configuration with the Kubernetes provider | One more service, identity and private endpoint for a handful of values; worth it for companies that already use it |
