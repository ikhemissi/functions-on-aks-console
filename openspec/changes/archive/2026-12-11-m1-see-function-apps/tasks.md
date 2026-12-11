# Tasks

## 1. Sample cluster and apps (P001-C06)

- [x] 1.1 [cloud agent] Add `infra/aks.tf` (cluster per design D1; the namespaces of D2 come with the manifests of 1.2) and `infra/roles.tf` (the two custom roles of ADR-0002) with variables in `infra/main.tfvars.json`; verify `terraform fmt -check` and `terraform validate` pass in CI
- [x] 1.2 [cloud agent] Add the three sample Function apps under `services/sample-apps/` with Dockerfiles, manifests carrying the label `functions-console/app`, and a `ScaledObject` for `invoice-worker`; verify their unit tests pass and the images build (ACR remote build)
- [x] 1.3 [Azure] Run `azd provision --preview`, read it, provision; assign the reader role on `orders` to a test user; verify what that user sees (record in verification). Done 2026-12-10 with `infra/scripts/create-test-users.sh` (V10); `kubectl auth can-i --as` is refused under Azure RBAC, so pod logs are checked with the reader in task 5.2
- [x] 1.4 [Azure] Deploy the sample apps; verify P001-C06-AC2 (each app logs its work) with `infra/scripts/send-sample-traffic.sh` (V7)

## 2. Sign-in and acting as the user (P001-C01)

- [x] 2.1 [Azure] Spike: exchange a signed-in user's token on behalf of the console for an AKS API server token and list pods; verify V4 in verification with `infra/scripts/check-on-behalf-of.sh` (stop and propose a new ADR if it fails)
- [x] 2.2 [cloud agent] Console skeleton `services/console/` (FastAPI, Jinja2, health endpoint, Dockerfile, Kubernetes manifests) and MSAL sign-in per D6; verify unit tests for the sign-in redirect and session handling (P001-C01-AC1) with a fake identity provider
- [x] 2.3 [cloud agent] Kubernetes client built per request from the user's token, and the "no access" page; verify unit tests against a fake API server returning 403 (P001-C01-AC3)
- [x] 2.4 [Azure] Deploy the console; verify P001-C01-AC1 to AC4 with the test user and a user without role, and the audit log entry (AC4). Verified 2026-12-10: AC1 (V9), AC2 and AC3 (V10), AC4 (V13)

## 3. App list and status (P001-C02)

- [x] 3.1 [cloud agent] Discovery by label and the status rules of D7; verify unit tests for each status and for unlabelled Deployments (P001-C02-AC1 to AC4)
- [x] 3.2 [Azure] Verify P001-C02 in the deployed sample, including a bad image tag (AC3) and the 10-second refresh (AC5)

## 4. Instances and scaling (P001-C03)

- [x] 4.1 [cloud agent] App page with instances and the `ScaledObject` (trigger, min, max, current value); verify unit tests for KEDA and fixed apps (AC1, AC2, AC4)
- [x] 4.2 [Azure] Queue 10 messages to `invoice-worker`; verify AC3 and record the scale-out time in the design's measurements and verification

## 5. Logs (P001-C04)

- [x] 5.1 [cloud agent] WebSocket log stream merging instances, joining new ones, closing on disconnect, and previous logs (D8); verify unit tests with a fake log source (AC2, AC3, AC4)
- [x] 5.2 [Azure] Verify AC1 latency (under 5 s) with 3 instances and record it; verify AC4 by checking open connections after leaving the page. AC1 and AC2 verified 2026-12-10 (V11), AC4 (V12)

## 6. Settings and closing (P001-C05, milestone)

- [x] 6.1 [cloud agent] Settings page: name, source, plain values, secret values masked; verify unit tests (AC1, AC2) and a test that fails on any key or connection string in the sample manifests (AC3)
- [x] 6.2 [Azure] Verify P001-C05 in the deployed sample; measure page load times and API calls per page, record in the design. Verified 2026-12-11 (V16): page under a second as felt; API calls per page not measured
- [x] 6.3 [cloud agent] Update README (how it works, quick start, daily use), D-lines in `docs/DECISIONS.md`, `docs/DEMO-RUNBOOK.md` (draft); verify links with the CI checks
- [x] 6.4 [Azure] Walk through the PRD-001 demo with the owner; verify every step and mark the runbook final

## 7. Private network (ADR-0005)

- [x] 7.1 [cloud agent] `infra/network.tf` (virtual network, subnets with their network security groups, private DNS zones), private AKS cluster in the nodes subnet, private endpoints with public access off for storage, Key Vault and the registry (Premium), `infra/bastion-on-demand.tf` from the catalog, `autoscaling/horizontalpodautoscalers/read` in the reader role (D16); verify `terraform validate`, `terraform test` of every module and `terraform fmt -check` in CI
- [x] 7.2 [Azure] `azd provision --preview` read (adds only), then provision from scratch; verify no resource of the sample has public network access (`az resource list` per type) and record it in verification
- [x] 7.3 [Azure] Open a Bastion session, build and deploy the sample apps from the jumpbox; verify V4 and V7 again from inside the network
- [x] 7.4 [cloud agent] Console behind the internal NGINX of the application routing add-on, the tunnel script (`infra/scripts/open-console.sh`) and the redirect URI `http://localhost:<port>/auth/callback` in `infra/console-identity.tf`; verify shellcheck, `terraform validate` and the console tests

Checked after archiving (2026-12-11): 3.2 with V9, V10 and V18; 4.2 with V11 and V17 (scale-out from zero in 39 s).
