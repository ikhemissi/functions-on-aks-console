# ADR-0002 — The console acts on the cluster as the signed-in user

**Status:** accepted · **Date:** 2026-12-08 (accepted 2026-12-09) · `pods/exec` moved from the operator role to a debugger role by [ADR-0007](ADR-0007-debugger-role-for-exec.md) (2026-12-16)

## Context

The console must never widen anybody's rights (objective O2 in [PRD-000](../prd/PRD-000-product-overview.md)) and every action must be traceable to a person (P001-C01-AC4, P003-C01-AC4). AKS can authorise Entra identities with Azure role assignments, scoped to the cluster or a namespace ([Azure RBAC for Kubernetes authorization](https://learn.microsoft.com/en-us/azure/aks/manage-azure-rbac)).

The built-in roles do not match the console's needs [Verified with `az role definition list`, 2026-12-08]:

| Built-in role | Secrets | Pod logs and exec | KEDA `ScaledObject` |
|---|---|---|---|
| Azure Kubernetes Service RBAC Reader | no | `pods/read` only | no |
| Azure Kubernetes Service RBAC Writer | read and write | `pods/*` | no |
| Azure Kubernetes Service RBAC Admin | all (`*`) | all | all |

## Decision

- Users sign in with Entra ID; the console exchanges their token for one scoped to the cluster's API server (on-behalf-of flow, [Microsoft identity platform](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow)) and calls the API server with it. The console has no Kubernetes rights of its own beyond what it needs to run.
- The cluster uses Azure RBAC for Kubernetes authorization; the sample defines two custom roles, assignable per namespace:
  - *Functions console reader* (M1): read Deployments, ReplicaSets, Pods, pod logs, ConfigMaps, Events and custom resources (for KEDA `ScaledObject`s); no Secrets.
  - *Functions console operator* (M2–M3): the reader's rights, plus restarting and scaling Deployments, editing ConfigMaps and custom resources, and `pods/exec`.
- The console's pod proves it is the console's app registration with a federated credential trusting its Kubernetes service account (Workload Identity): no client secret.

## Why hard to reverse

The identity model shapes every call the console makes, the app registration and consent, the cluster's authorization mode and the roles teams are given. Moving to a console identity with its own permission checks later means re-implementing authorization in the console, re-issuing role assignments and re-reviewing the security of every feature.

## Consequences

- Access is managed in one place (Azure role assignments); the audit log shows the person, not the console.
- The console needs an Entra app registration with permission to call the AKS API on the user's behalf, and admin consent in the tenant.
- The on-behalf-of exchange to the AKS API server works with the federated credential; the API server sees the user and denies the console's own identity ([verification V4](../verification.md)).
- Azure has no data action per custom resource kind: the roles grant all custom resources of their scope; narrowing them to KEDA needs an ABAC condition on the assignment, in preview ([V5](../verification.md)).
- Whether `pods/read` covers pod logs is [Unknown] until tested with a reader in M1.
- Clusters using local accounts or Kubernetes RBAC with Entra groups only are out of scope of the sample.

## Alternatives

| Option | Why not |
|---|---|
| The console's own managed identity with broad rights, and roles checked by the console | The console becomes a privileged path into the cluster; the audit log loses the person |
| Built-in AKS RBAC roles only | Reader cannot read KEDA objects (scaling view) and Writer gives Secrets; neither fits |
| Kubernetes RBAC bound to Entra groups | Two places to manage access; not the Azure-native path the sample shows |
