# Proposal

## Why

Milestone 1 lets developers see their Function apps on AKS; on-call engineers still need `kubectl` to act on them. Milestone 2 ([PRD-002](../../../docs/prd/PRD-002-manage.md)) adds the everyday changes Kudu and the App Service portal allow (restart, scale, edit a setting) and the deployment history, made as the operator and visible in the cluster's audit log.

## What Changes

- Restart an app (rolling) and change its scaling limits, for users with the operator role; disabled with the reason for others.
- Edit settings in a ConfigMap the console owns per app ([ADR-0006](../../../docs/adr/ADR-0006-console-owned-settings.md)); the deployment's own settings and secrets stay read-only.
- A deployment history page from the Deployment's ReplicaSets.
- Changes are POST forms with a confirmation and a per-session token against cross-site requests.
- The sample apps opt in to console settings; the test user gets the operator role on `invoices`.

## Capabilities

### New Capabilities

- `app-lifecycle`: restart and scaling limits (P002-C01, P002-C02).
- `settings-edit`: settings kept by the console (P002-C03).
- `deployment-history`: images and restarts over time (P002-C04).

### Modified Capabilities

None. `settings-view` keeps its requirements; the page gains edit controls defined in `settings-edit`.

## Impact

- `services/console/`: new modules for changes and history, forms and confirmation pages, a CSRF token, access checks with `SelfSubjectAccessReview`; tests against the fake API server.
- `services/sample-apps/*/manifests/deployment.tmpl.yaml`: `envFrom` with the optional console ConfigMap.
- `infra/scripts/create-test-users.sh`: operator role on `invoices` for the reader test user.
- README, verification, demo runbook.
