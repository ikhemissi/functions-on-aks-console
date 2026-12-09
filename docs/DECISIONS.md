# Decisions

Choices made for this sample, and why. Newest last; a decision that changes is superseded by a new line, not rewritten. Hard-to-reverse decisions also have an [ADR](adr/README.md) with their context, consequences and alternatives; the others live here only.

| # | Date | Decision | Why |
|---|---|---|---|
| D1 | 2026-12-08 | Requirements are spec-driven: PRD-000 holds the business need (no separate BRD), one PRD per milestone (plan + capabilities), OpenSpec changes cite capability identifiers. | One place per kind of fact; agents link instead of copying ([PRD guide](prd/README.md)). |
| D2 | 2026-12-08 | The console is a web app running in the cluster it manages ([ADR-0001](adr/ADR-0001-web-console-in-the-cluster.md)). | Nothing to install, like Kudu; in-cluster access to the API server. |
| D3 | 2026-12-08 | The console acts on the cluster as the signed-in user, with two custom roles ([ADR-0002](adr/ADR-0002-act-as-the-signed-in-user.md)). | No widened rights, person-level audit; built-in AKS roles do not fit ([verification V3](verification.md)). |
| D4 | 2026-12-08 | The Kubernetes API is the only source of truth; Function apps carry the label `functions-console/app` ([ADR-0003](adr/ADR-0003-kubernetes-api-is-the-source-of-truth.md)). | No stale copy, permissions enforced by the cluster. |
| D5 | 2026-12-08 | The backend is Python 3.13 with FastAPI ([ADR-0004](adr/ADR-0004-python-fastapi-backend.md)). | The repository's toolchain; WebSocket streaming. |
| D6 | 2026-12-09 | AKS Free tier, one system pool of 2 × Standard_D2as_v7 (`AKS_NODE_VM_SIZE`, `AKS_NODE_COUNT`), managed KEDA, Workload Identity, local accounts disabled. | Smallest cluster that shows the pattern; Standard_D2s_v5 was not offered to the test subscription ([V6](verification.md)). |
| D7 | 2026-12-09 | The console's roles grant `customresources/read` (and `/write` for the operator) to reach KEDA `ScaledObject`s, without an ABAC condition for now. | No per-kind data action exists; the ABAC condition that narrows it is in preview ([V5](verification.md)). |
| D8 | 2026-12-09 | `CONSOLE_TRUSTS_AZURE_CLI=true` pre-authorises the Azure CLI on the console's scope, off by default. | Lets `infra/scripts/check-on-behalf-of.sh` test the identity model from a terminal without a consent prompt ([V4](verification.md)). |
| D9 | 2026-12-09 | The sample apps are Python Function apps in containers, one namespace and one workload identity each; they share one Entra-only storage account (host storage, `invoices` queue) with their own host ids. | One language in the repository (PRD-001 open decision); per-namespace roles and per-app identities without one account per app. |
| D10 | 2026-12-09 | The sample apps' logic is in plain modules tested with the standard library's `unittest`. | No new test dependency for code that does not touch Azure. |
| D11 | 2026-12-09 | The console keeps the on-behalf-of exchange of ADR-0002: sign-in asks for the console's own scope; the server exchanges it for an AKS token. Sessions live in the console's memory (one replica); the cookie holds only a random id. | The owner's choice over requesting the AKS scope at sign-in; no token reaches the browser. |
| D12 | 2026-12-09 | The console is its own uv project (`services/console`, Python 3.13), with FastAPI, Jinja2, MSAL and the Kubernetes client, and pytest with httpx2 for tests. | ADR-0004; the lock file pins what the image installs; Starlette's test client recommends httpx2. |
