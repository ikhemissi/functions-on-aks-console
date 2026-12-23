# Tasks

## 1. Telemetry (P004-C01, P004-C02)

- [x] 1.1 [cloud agent] `infra/observability.tf`: *Monitoring Metrics Publisher* on Application Insights for each sample app identity; output `APPLICATIONINSIGHTS_CONNECTION_STRING` already exists; verify `terraform fmt -check -recursive` and `terraform validate` in `infra/`
- [x] 1.2 [cloud agent] Sample manifests: `APPLICATIONINSIGHTS_CONNECTION_STRING` and `APPLICATIONINSIGHTS_AUTHENTICATION_STRING` with the app's client ID (design D1); verify `test_sample_manifests` extended to check every sample app has both and no instrumentation key
- [x] 1.3 [cloud agent] `send-sample-traffic.sh`: `--malformed N` queues N malformed messages (default 1); verify `shellcheck -x`

## 2. Cluster data (P004-C01-AC1, P004-C02-AC2, P004-C03)

- [x] 2.1 [cloud agent] `infra/aks.tf`: monitoring add-on with managed identity; `infra/observability.tf`: data collection rule with the three streams, the app namespaces, 5-minute interval, and its association (design D2); verify `terraform validate`

## 3. Workbook (P004-C01 to C03)

- [x] 3.1 [cloud agent] `infra/workbooks/function-apps.json` template and its `azurerm_application_insights_workbook`: app parameter; Usage (executions, p50/p95 per function per hour, instances over time); Errors (failures by message with a trace link, restarts with reason); Cost (D3, D6); output `OBSERVABILITY_WORKBOOK_URL`; verify `terraform validate` and that the JSON parses (`python3 -m json.tool`)
- [x] 3.2 [cloud agent] KQL of each view in `infra/workbooks/queries/*.kql`, included in the template; verify each file is referenced by the template
- [x] 3.3 [cloud agent] Fix of V30 (link): no documented way to pass workbook parameter values in the portal link, so Namespace and App select their first value (the dropdown query's `selected` column) instead of "Any one", and `OBSERVABILITY_WORKBOOK_URL` stays without placeholders; verify the render test
- [x] 3.4 [cloud agent] Fix of V30 (cost): replace the `ClusterDailyCost` text parameter with a merge step joining each app's share per day (KQL) and the cluster's cost per day (Cost Management) on the day, cost = share × cluster cost; the shares table stays on its own; verify the render test, `terraform validate`

## 4. Console link (design D5)

- [x] 4.1 [cloud agent] `CONSOLE_OBSERVABILITY_URL` setting, link on the app page with `{namespace}` and `{app}` replaced and URL-encoded, nothing when unset; console manifest passes the setting from the azd value; verify tests for set and unset

## 5. On the cluster

- [x] 5.1 [Azure] `azd provision --preview` (role assignments, monitoring add-on, data collection rule, workbook; no destroy), `azd provision`; `azd deploy --all` from the jumpbox; verify the monitoring agent pods run (`kubectl -n kube-system get pods -l component=ama-logs`)
- [x] 5.2 [Azure] Post 10 orders; verify requests of `create_order` and `invoice_order` in Application Insights with the app's role name, and record the delay (P004-C01); if the host cannot authenticate with the workload identity, stop and apply the design's fallback
- [x] 5.3 [Azure] Queue 5 malformed messages and restart an instance by killing its process; verify the workbook's Errors tab (P004-C02-AC1, AC2)
- [x] 5.4 [Azure] (V32, V33) After a day: Usage tab on `invoice-worker` (P004-C01-AC1); the daily ingestion of Container Insights and Application Insights (`Usage` table) and its cost, in verification and the README's cost section
- [x] 5.5 [Azure] (V39, 4 full days, D57) After 7 days: Cost tab; apps plus shared equal Cost Management's cluster cost within 10 % (P004-C03-AC1)
- [x] 5.6a Link fixed with the portal's `NotebookParams` input (D54, V34); verify `terraform validate`, the owner opens `orders-api` and `nightly-report` from the console
- [x] 5.6b Zero instances in the Running instances chart (#22): provisioned and checked in the portal (V35, V38)
- [x] 5.6 [Azure] (V40) From `orders-api` in the console, open the workbook (D5); walkthrough of the PRD-004 demo with the owner; README (capabilities, roles to read the workbook, cost), runbook (M4 steps), verification
