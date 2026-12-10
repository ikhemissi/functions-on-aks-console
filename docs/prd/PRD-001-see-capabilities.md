# PRD-001 — See: capabilities

The behaviour the milestone delivers. Identifiers are stable: never renumber (see [README](README.md)).

## P001-C01 — Sign in and see only what my roles allow

**Outcome:** a person signs in with their Entra account and the console shows exactly what their own roles on the cluster allow; the console adds no rights of its own.

**User stories**

- **P001-C01-US1:** As an app developer, I want to sign in with my work account so that I don't need a kubeconfig file.
- **P001-C01-US2:** As a platform operator, I want the console to use the roles I already assign on the cluster so that I manage access in one place.
- **P001-C01-US3:** As a user without access, I want to be told why I see nothing so that I know whom to ask.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | A user not signed in | They open the console | They are sent to the Entra sign-in page and come back signed in |
| AC2 | A developer with the console's reader role on namespace `orders` only | They open the app list | They see `orders-api` only |
| AC3 | A user with no role on the cluster | They open the app list | An empty list and the message "You have no access to Function apps on this cluster; ask your platform team", no error |
| AC4 | Any signed-in user | They do anything | The cluster's audit log records the user's own identity, not the console's |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Roles the sample creates | Decided: two custom roles, *Functions console reader* (M1) and *Functions console operator* (M2–M3), see [ADR-0002](../adr/ADR-0002-act-as-the-signed-in-user.md) | Owner (2026-12-09) |

## P001-C02 — List of Function apps and their status

**Outcome:** a user sees the Function apps they may see, grouped by namespace, each with a status they understand without knowing Kubernetes.

**User stories**

- **P001-C02-US1:** As an app developer, I want to see my Function apps and whether they are healthy so that I know at a glance if something is wrong.
- **P001-C02-US2:** As an on-call engineer, I want failing apps shown first so that I start with the right one.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | The three sample apps running | The operator opens the list | Three rows: name, namespace, image tag, instances (ready / desired), status *Running* |
| AC2 | `invoice-worker` scaled to zero | The list is shown | Its status is *Idle (scaled to zero)*, not an error |
| AC3 | An app whose instances fail to start (bad image tag) | The list is shown | Its status is *Failing*, with the reason in plain words ("image not found"), and it is listed first |
| AC4 | A Kubernetes Deployment that is not a Function app | The list is shown | It is not listed |
| AC5 | An app is added to the cluster | The user refreshes the list | It appears within 10 seconds |

## P001-C03 — Instances and scaling

**Outcome:** a user sees how many instances an app runs, why, and the limits that apply.

**User stories**

- **P001-C03-US1:** As an app developer, I want to see the instances of my app and their age and restarts so that I spot crash loops.
- **P001-C03-US2:** As an app developer, I want to see what scales my app (trigger, minimum, maximum, current value) so that I understand why it has N instances.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `orders-api` with 2 instances | The user opens it | Each instance with its state, age, restart count and node |
| AC2 | `invoice-worker` scaled by its queue (minimum 0, maximum 10) | The user opens it | Trigger *Storage queue*, minimum 0, maximum 10, the current queue length and the current instance count |
| AC3 | 10 messages added to the queue | The user watches the page | Instances appear within the time KEDA takes (measured and recorded in verification), without reloading the page |
| AC4 | An app without KEDA scaling | The user opens it | *Fixed number of instances: N* |

## P001-C04 — Live logs

**Outcome:** a user streams the logs of all instances of an app, like the Kudu log stream.

**User stories**

- **P001-C04-US1:** As an app developer, I want to stream the logs of every instance of my app in one view so that I follow a request across instances.
- **P001-C04-US2:** As an on-call engineer, I want to see the last lines before an instance restarted so that I see why it crashed.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `invoice-worker` processing messages on 3 instances | The user opens the log stream | Lines of the 3 instances arrive within 5 seconds of being written, each tagged with its instance |
| AC2 | The log stream open | An instance is added | Its lines join the stream without reloading |
| AC3 | An instance that restarted after a crash | The user opens its previous logs | The last 500 lines before the restart |
| AC4 | The log stream open for 30 minutes | The user leaves the page | The stream to the cluster is closed within 30 seconds |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Logs older than the running instances | Not in M1; the workbook (M4) links to Log Analytics | Owner |

## P001-C05 — Settings, read-only

**Outcome:** a user reads an app's settings the way Kudu shows the environment, without seeing secret values they are not entitled to.

**User stories**

- **P001-C05-US1:** As an app developer, I want to see my app's settings and where each comes from so that I check its configuration.
- **P001-C05-US2:** As a platform operator, I want secret values masked by default so that a screen share does not leak them.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | `orders-api` with plain settings and settings from a secret | The developer opens its settings | Each name, its source (plain, config map, secret) and the plain values; secret values shown as `••••` |
| AC2 | A user with the console reader role only | They try to reveal a secret value | They cannot: the role grants no access to secrets, and the console says so |
| AC3 | Any settings page | It is shown | No setting holds a key, password or connection string for an Azure service in the sample (identity only) |

## P001-C06 — Sample cluster and apps

**Outcome:** a reader deploys a cluster with three fictional Function apps to try the console on.

**User stories**

- **P001-C06-US1:** As a reader of the sample, I want `azd up` to create the cluster, the console and the sample apps so that I try everything in one command.

**Acceptance criteria**

| # | Given | When | Then |
|---|---|---|---|
| AC1 | A clean clone and the README's prerequisites | `azd up` | The cluster, the console and `orders-api`, `invoice-worker`, `nightly-report` run; the console's address is printed |
| AC2 | The sample deployed | `orders-api` is called, a message is queued, the timer fires | Each app logs its work, visible in the console |
| AC3 | The sample deployed | `azd down --purge` | Nothing is left in the subscription |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Language of the sample apps | Decided: Python, the same as the console ([D9](../DECISIONS.md)) | Owner (2026-12-09) |
| Console's address | Decided: private only; the sample reaches it through a Bastion tunnel at `http://localhost:<port>` ([ADR-0005](../adr/ADR-0005-private-only.md)) | Owner (2026-12-09) |
