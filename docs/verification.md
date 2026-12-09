# Verification

What was checked, how and when. The README states only what this page shows, or says "expected" and why.

| # | Check | How | Result |
|---|---|---|---|
| V1 | TODO: what must be true | TODO: the command, query or steps | pending |
| V2 | The cost of an idle day, and of a day of use | Cost Management, by meter and day | pending |
| V3 | Built-in AKS RBAC roles do not cover the console's reads: Reader has no Secrets and no KEDA `ScaledObject`; Writer has Secrets but no KEDA; Admin has all | `az role definition list --name "Azure Kubernetes Service RBAC Reader"` (and Writer, Admin), `--query "[0].permissions[0].dataActions"` | confirmed, 2026-12-08, Azure CLI, built-in role definitions of that date |
| V4 | The console can exchange a signed-in user's token on their behalf for one accepted by the AKS API server, with no secret; the API server sees the user; the console's own identity has no rights | `infra/scripts/check-on-behalf-of.sh`: in a pod running as the console's service account, on-behalf-of exchange with the workload identity's federated token, list pods, `SelfSubjectReview`, then the same call with the service account's own token ([ADR-0002](adr/ADR-0002-act-as-the-signed-in-user.md)) | confirmed, 2026-12-09: exchange ok, pods listed, user name matches the signed-in user, service account denied (HTTP 403); AKS 1.36.6, Azure RBAC for Kubernetes, Workload Identity |
| V5 | KEDA `ScaledObject`s cannot be named in an Azure custom role: `Microsoft.ContainerService/managedClusters/keda.sh/scaledobjects/read` is rejected (`InvalidDataActionOrNotDataAction`); custom resources are covered by `managedClusters/customresources/read` and `/write`, narrowed per group and kind only by an ABAC condition on the assignment (preview) | `azd provision` with the action in `infra/roles.tf`; [Microsoft Entra ID authorization for the Kubernetes API](https://learn.microsoft.com/en-us/azure/aks/entra-id-authorization) (updated 2026-08-18) | confirmed, 2026-12-09 |
| V6 | `azd provision` creates the cluster, the roles and the console's identity | `azd provision --preview` (adds only), then `azd provision` | confirmed, 2026-12-09: 9 min 39 s; one system pool of 2 × Standard_D2as_v7 (Standard_D2s_v5 was not offered to the test subscription in francecentral); azurerm 4.81.0, azuread 3.10.0, azapi 2.14.0 |
