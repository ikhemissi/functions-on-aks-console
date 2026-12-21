# Design

## Context

The console acts only as the signed-in user ([ADR-0002](../../../docs/adr/ADR-0002-act-as-the-signed-in-user.md)) and everything is private except monitoring ingestion, which stays on public endpoints with Entra authentication only ([ADR-0005](../../../docs/adr/ADR-0005-private-only.md)). The sample already has Log Analytics and an Application Insights resource with local authentication off (`infra/monitoring.tf`, shared block); today no app sends to it and the cluster has no Container Insights (`infra/aks.tf` has no `oms_agent`). The apps reach storage with their workload identity (`AzureWebJobsStorage__credential: workloadidentity`). Choices made with the owner on 2026-12-17: Functions telemetry to Application Insights with Entra; Container Insights limited to inventory and events; cost split by requested resources; an Azure Monitor workbook linked from the console, keeping the console's rights and network unchanged; evolve towards other backends (OpenTelemetry, Elastic) when customers need it.

## Goals / Non-Goals

**Goals:** every acceptance criterion of [PRD-004 capabilities](../../../docs/prd/PRD-004-observe-capabilities.md) on the private cluster, and the measured added cost of the new telemetry.

**Non-Goals:** alerts and budgets (the workbook links to where they are set); charts inside the console; other backends (OpenTelemetry export, Elastic); container logs in Log Analytics (the console streams them).

## Decisions

| # | Decision | Alternatives | Why |
|---|---|---|---|
| D1 | The Functions host sends to Application Insights in its default mode: `APPLICATIONINSIGHTS_CONNECTION_STRING` and `APPLICATIONINSIGHTS_AUTHENTICATION_STRING=Authorization=AAD;ClientId=<app identity>`; each app identity gets *Monitoring Metrics Publisher* on the resource | OpenTelemetry mode (`telemetryMode`) | Owner's choice of Application Insights; the default mode fills `requests` and `exceptions`, which the workbook queries; OpenTelemetry stays the path to other backends (D45) |
| D2 | Container Insights through the AKS monitoring add-on with managed identity, and a data collection rule with only `Microsoft-KubePodInventory`, `Microsoft-KubeEvents` and `Microsoft-Perf` (container requests), namespace filter on the app namespaces, 5-minute interval | Managed Prometheus with kube-state-metrics | Owner's choice: fewest parts; its volume is measured (task 5.4) |
| D3 | Cost per app: Cost Management's daily cost of the cluster (its resource and node resource group), split by each app's share of requested CPU and memory (half each) over the day, from `Perf`; the cluster's remaining capacity and add-ons are "shared" | AKS cost analysis add-on (Standard tier) | Owner's choice: no tier change (~$73/month) and no EA/MCA restriction; D44 |
| D4 | One workbook (`azurerm_application_insights_workbook`) with an app parameter and three tabs (Usage, Errors, Cost); its JSON is a template file in `infra/workbooks/`, the workspace and Application Insights IDs passed in | Three workbooks | One link per app; parameters shared |
| D5 | The console shows "Usage, errors and cost" on the app page when `CONSOLE_OBSERVABILITY_URL` is set, replacing `{namespace}` and `{app}` (URL-encoded); the sample sets it to the workbook's portal URL with the app as a parameter | Charts in the console | No new rights or network for the console; a company can point it at Kibana or Grafana |
| D6 | Cost queries use the workbook's Azure Resource Manager data source (Cost Management query API) with the viewer's own rights | Exporting costs to the workspace | Nothing to schedule; viewers need Cost Management Reader |

## Risks / Trade-offs

- **Entra authentication with a workload identity** [Inference]: `APPLICATIONINSIGHTS_AUTHENTICATION_STRING` with `ClientId` is documented for managed identities; whether the Functions host obtains the token through AKS workload identity is checked first (task 5.2). Fallback: OpenTelemetry mode with the Azure Monitor exporter and a workload identity credential (a code change in the apps).
- **Monitoring agent on a full cluster:** the add-on's agents request CPU on nodes already at 94–99 % requested (V21); a pending agent is shown by the scheduler reason (D36); fallback: a larger node size (`AKS_NODE_VM_SIZE`).
- **Workbook parameters from a URL** [Inference]: if the portal does not take the app from the link, the workbook opens on its first app and the user picks one; recorded in task 5.6. On 2026-12-18 no Microsoft Learn page documented passing parameter values in a workbook's portal link, so the workbook opens on its first namespace and app (task 3.3). On 2026-12-19 the portal's undocumented `NotebookParams` link input selected the app (V34, D54); the first app stays the default.
- **Cost API from a workbook** [Inference]: the Cost Management query is a POST; if the ARM data source does not support it, the cost tab links to Cost Management filtered on the cluster and shows the request shares alone. The POST works (V30), but passing its rows to KQL through a text parameter failed; the split is a workbook merge step instead (task 3.4), whose join of a KQL date key with Cost Management's `yyyyMMdd` number and computed cost column are checked on the cluster (task 5.5).

## Measurements

To fill during apply: delay from an execution to its record in Application Insights; the daily volume and cost of Container Insights and Application Insights on the idle sample; the cost split's match with Cost Management after 7 days.
