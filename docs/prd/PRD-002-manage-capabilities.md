# PRD-002 — Manage: capabilities

**Draft:** stories and headline acceptance criteria; detailed when the milestone is planned. Identifiers are stable: never renumber (see [README](README.md)).

## P002-C01 — Restart an app

**Outcome:** an operator restarts an app the way Kudu's restart does, instance by instance.

- **P002-C01-US1:** As an on-call engineer, I want to restart an app with one confirmation so that I recover it quickly.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `orders-api` with 2 instances under steady load | The operator restarts it | Instances are replaced one by one; no request fails |
| AC2 | A user with the reader role only | They open the app | The restart button is disabled, with the reason |

## P002-C02 — Change scaling limits

**Outcome:** an operator changes an app's minimum and maximum instances.

- **P002-C02-US1:** As an on-call engineer, I want to raise the maximum instances of a busy app so that it catches up with its queue.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `invoice-worker` with maximum 10 | The operator sets 20 | The new maximum applies within 30 seconds and is shown |
| AC2 | A value outside 0–100 or a minimum above the maximum | The operator saves | The change is refused with the reason |

## P002-C03 — Edit settings

**Outcome:** an operator adds, changes or removes a plain setting; the app restarts to use it.

- **P002-C03-US1:** As an app developer, I want to change a setting from the console so that I don't need to edit Kubernetes files.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `orders-api` | The operator changes a plain setting and confirms the restart | The instances run with the new value |
| AC2 | A secret-backed setting | The operator opens it | Read-only in the console, with a link to where the secret is managed |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Edit secret-backed settings | No: secrets stay in Key Vault and the teams' pipelines | Owner |

## P002-C04 — Deployment history

**Outcome:** a user sees which image ran when, like Kudu's deployment list.

- **P002-C04-US1:** As an on-call engineer, I want to see the last deployments of an app so that I link an incident to a change.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `orders-api` deployed three times | The user opens its history | Three entries: image tag, date, revision, newest first |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Roll back from the history | Not in M2 (deployments stay with pipelines) | Owner |
