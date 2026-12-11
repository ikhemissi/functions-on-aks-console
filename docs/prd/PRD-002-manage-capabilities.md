# PRD-002 — Manage: capabilities

The behaviour the milestone delivers. Identifiers are stable: never renumber (see [README](README.md)).

## P002-C01 — Restart an app

**Outcome:** an operator restarts an app the way Kudu's restart does, instance by instance.

**User stories**

- **P002-C01-US1:** As an on-call engineer, I want to restart an app with one confirmation so that I recover it quickly.
- **P002-C01-US2:** As a platform operator, I want only people with the operator role to restart apps, and every restart traceable to them.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `orders-api` with 2 instances under steady load (one order a second) | The operator restarts it and confirms | Instances are replaced one by one; no order fails |
| AC2 | A user with the reader role only on that app's namespace | They open the app | The restart button is disabled, with the reason ("your role on this namespace does not allow changes") |
| AC3 | Any restart | It is done | The cluster's audit log records it under the operator's own name |

## P002-C02 — Change scaling limits

**Outcome:** an operator changes an app's minimum and maximum instances (KEDA) or its fixed number of instances.

**User stories**

- **P002-C02-US1:** As an on-call engineer, I want to raise the maximum instances of a busy app so that it catches up with its queue.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `invoice-worker` with maximum 10 | The operator sets 20 | The new maximum applies within 30 seconds and is shown |
| AC2 | A value outside 0–100 or a minimum above the maximum | The operator saves | The change is refused with the reason |
| AC3 | An app without KEDA (`orders-api`, 1 instance) | The operator sets 2 instances | Two instances run within the time Kubernetes needs to start one |
| AC4 | Any change of limits | It is saved | The page says the next deployment of the app resets the limits to its manifest |

## P002-C03 — Edit settings

**Outcome:** an operator adds, changes or removes settings of an app, kept by the console across deployments ([ADR-0006](../adr/ADR-0006-console-owned-settings.md)); the app restarts to use them.

**User stories**

- **P002-C03-US1:** As an app developer, I want to change a setting from the console so that I don't need to edit Kubernetes files.
- **P002-C03-US2:** As a platform operator, I want the deployment's own settings and secrets to stay read-only in the console so that the pipelines remain the source of truth for them.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `orders-api`, which opts in to console settings | The operator adds `ORDERS_CURRENCY=EUR` and confirms the restart | The instances run with `ORDERS_CURRENCY=EUR`; the setting shows "set in the console" |
| AC2 | A secret-backed setting | The operator opens the settings | It is read-only, with "managed where the Secret is managed" |
| AC3 | A setting the deployment sets (`FUNCTIONS_WORKER_RUNTIME`) | The operator tries to add or change it | Refused: "set by the deployment; change it in the app's pipeline" |
| AC4 | A setting added in the console | The app is deployed again by its pipeline | The setting is still there and in effect |
| AC5 | An app that does not opt in | The operator opens the settings | Read-only, with the one line to add to the app's manifest |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Edit secret-backed settings | Decided: no; secrets stay where they are managed | Owner (2026-12-11) |

## P002-C04 — Deployment history

**Outcome:** a user sees which image ran when, like Kudu's deployment list.

**User stories**

- **P002-C04-US1:** As an on-call engineer, I want to see the last deployments of an app so that I link an incident to a change.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `orders-api` deployed three times | The user opens its history | Three entries: image tag, date, revision, newest first, the current one marked |
| AC2 | A restart or a settings change | The user opens the history | It appears as its own entry, labelled as a restart, not as a new image |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Roll back from the history | Decided: not in M2 (deployments stay with pipelines) | Owner (2026-12-11) |
