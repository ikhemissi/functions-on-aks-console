# Proposal

## Why

Milestones 1 to 3 show an app's state and let people act on it; nobody can yet see how much each app is used, how often it fails, or what it costs over time. Milestone 4 ([PRD-004](../../../docs/prd/PRD-004-observe.md)) adds an Azure Monitor workbook per app, opened from the console, for app developers, on-call engineers and cost owners.

## What Changes

- The sample apps send their Functions telemetry (requests, durations, exceptions, logs) to the sample's Application Insights, with Entra authentication through each app's workload identity: no key (P004-C01, P004-C02).
- Container Insights collects only pod inventory, Kubernetes events and container CPU and memory requests for the app namespaces, no container logs: instances, restarts and requests over time (P004-C01-AC1, P004-C02-AC2, P004-C03).
- An Azure Monitor workbook, deployed by Terraform: executions and p50/p95 durations per function per hour, instances over time, failures grouped by message with their traces, restarts with their reason, and each app's cost per day, split from the cluster's cost by its share of requested CPU and memory (P004-C01 to C03).
- The console's app page links to the workbook through a configurable URL template (`CONSOLE_OBSERVABILITY_URL`), so a company can point it at another tool; no new rights or network for the console.
- `send-sample-traffic.sh` can queue several malformed messages (P004-C02-AC1).

## Capabilities

### New Capabilities

- `app-telemetry`: what the sample apps send, and how, without keys (P004-C01, P004-C02).
- `observability-workbook`: the workbook's views per app, including the cost split, and the console's link to it (P004-C01 to C03).

### Modified Capabilities

None: the console only gains a link, specified in `observability-workbook`.

## Impact

- `infra/`: a new `observability.tf` (Container Insights data collection rule and association, the workbook, the apps' *Monitoring Metrics Publisher* role assignments, outputs); `aks.tf` gains the monitoring agent (`oms_agent`); variables mapped in `main.tfvars.json`.
- `services/sample-apps/*/manifests/deployment.tmpl.yaml`: the Application Insights settings.
- `services/console/`: the optional link and its setting; manifest and README.
- `infra/scripts/send-sample-traffic.sh`; README (capabilities, cost, roles to read the workbook), runbook, verification, PRD-004.
