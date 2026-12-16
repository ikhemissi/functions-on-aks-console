# Design

## Context

The console acts only as the signed-in user ([ADR-0002](../../../docs/adr/ADR-0002-act-as-the-signed-in-user.md)), reads only the Kubernetes API ([ADR-0003](../../../docs/adr/ADR-0003-kubernetes-api-is-the-source-of-truth.md)), runs privately ([ADR-0005](../../../docs/adr/ADR-0005-private-only.md)), and keeps edited settings in a ConfigMap it owns ([ADR-0006](../../../docs/adr/ADR-0006-console-owned-settings.md)). The operator role already grants `apps/deployments/write`, `configmaps/write`, `customresources/write` and `pods/exec/action` (`infra/roles.tf`). Decisions D29–D32 in `docs/DECISIONS.md`.

## Goals / Non-Goals

**Goals:** every acceptance criterion of [PRD-002 capabilities](../../../docs/prd/PRD-002-manage-capabilities.md), checked on the private cluster with an operator and a reader.

**Non-Goals:** rollback; editing secrets; deploying images; shells and files (M3).

## Decisions

| # | Decision | Alternatives | Why |
|---|---|---|---|
| D1 | Restart: merge-patch the Deployment's pod template annotation `kubectl.kubernetes.io/restartedAt` with the current time | Delete pods one by one | What `kubectl rollout restart` does; the Deployment's strategy (`maxUnavailable: 0` in the sample) keeps instances serving |
| D2 | Scaling: merge-patch `spec.minReplicaCount`/`maxReplicaCount` of the ScaledObject; for an app without one, `spec.replicas` of the Deployment; 0–100, minimum not above maximum | Patch the HPA KEDA owns | KEDA would overwrite its HPA |
| D3 | Whether a button is enabled: a `SelfSubjectAccessReview` with the user's token (`patch deployments`, `patch scaledobjects.keda.sh`, `update configmaps`) in the app's namespace | Try the change and report a 403 | The reader sees why before clicking (P002-C01-AC2); the API server decides, as for every call. Whether Azure RBAC answers these reviews is [Inference], checked in task 4.2 |
| D4 | Settings: read `<app>-console-settings`; the app opts in when its first container has `envFrom` with that ConfigMap; names the Deployment sets in `env` are refused (env overrides envFrom); save = create or replace the ConfigMap, then restart (D1) | Patch the Deployment env | ADR-0006 |
| D5 | Changes are HTML forms posted with a per-session change token, confirmed in the browser (a confirm dialog), the Origin header matching the console's URL as for the log WebSocket; form bodies parsed with the standard library | JSON API with a front-end framework | No build step (M1 design D5); cookies are sent with cross-site posts |
| D6 | History: ReplicaSets owned by the Deployment, by `deployment.kubernetes.io/revision`, newest first; an entry whose image equals the previous one is labelled "restart or settings change" | Deployment events | Events expire after an hour; ReplicaSets keep the last ten revisions |

## Risks / Trade-offs

- **Azure RBAC and SelfSubjectAccessReview** [Inference]: if the reviews are refused or answer "no opinion", the buttons fall back to enabled and a 403 is reported on submit; checked in task 4.2.
- **Azure data actions for patch** [Inference]: whether `deployments/write` covers patch and `configmaps/write` covers create is checked with the operator test user (task 4.2).
- **Limits reset by the next deploy:** stated on the page (D30); companies wanting persistence add an override layer later.

## Measurements

To fill during apply: restart duration and failed orders during a restart under load (P002-C01-AC1); time for a new maximum to apply (P002-C02-AC1).
