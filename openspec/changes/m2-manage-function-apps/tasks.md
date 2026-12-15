# Tasks

## 1. Foundations

- [x] 1.1 [cloud agent] CSRF token per session, Origin check and a confirmation step for changes (D5); verify tests: a post without token or from another origin is refused, a confirmed post goes through
- [x] 1.2 [cloud agent] Access checks with `SelfSubjectAccessReview` (D3), falling back to enabled when the review is not answered; verify tests against the fake API server: reader gets disabled controls with the reason (P002-C01-AC2)

## 2. Restart and scaling (P002-C01, P002-C02)

- [x] 2.1 [cloud agent] Restart (D1) and scaling limits (D2) with validation and the "next deploy resets" note; verify tests for each scenario of `app-lifecycle`, including that every patch carries the user's token
- [x] 2.2 [cloud agent] Deployment history page (D6); verify tests for both scenarios of `deployment-history`

## 3. Settings (P002-C03)

- [x] 3.1 [cloud agent] Settings editing in `<app>-console-settings` (D4), deployment and secret settings read-only, opt-in hint; verify tests for each scenario of `settings-edit`
- [x] 3.2 [cloud agent] Sample apps opt in: `envFrom` with the optional console ConfigMap in their manifests; verify the manifest scan test and a test that the console sees them as opted in
- [x] 3.3 [cloud agent] An instance waiting for a node says why (scheduler reason, D36); verify `test_an_instance_waiting_for_a_node_says_why`

## 4. On the cluster

- [x] 4.1 [Azure] Operator role on `invoices` for the test user (`create-test-users.sh`), deploy from the jumpbox; verify the user is reader on `orders` and operator on `invoices` by signing in
- [x] 4.2 [Azure] Verify D3's reviews and the operator's patch/create rights on the cluster (buttons enabled on `invoices`, disabled on `orders`); record in verification
- [x] 4.3 [Azure] Restart `orders-api` under one order a second as the owner (`infra/scripts/send-orders-steadily.sh`, from the jumpbox); verify no failed order and the audit entry (P002-C01-AC1, AC3); record the restart duration
- [ ] 4.4 [Azure] Raise `invoice-worker`'s maximum to 20; verify it applies within 30 s (P002-C02-AC1); then `azd deploy invoice-worker` resets it (AC4)
- [ ] 4.5 [Azure] Add `ORDERS_CURRENCY=EUR` to `orders-api`; verify the instances have it, then `azd deploy orders-api` keeps it (P002-C03-AC1, AC4)
- [ ] 4.6 [Azure] History of `orders-api` after the restart and the settings change (P002-C04); walkthrough of the PRD-002 demo with the owner; README, runbook, verification
