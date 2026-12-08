# Decisions

Choices made for this sample, and why. Newest last; a decision that changes is superseded by a new line, not rewritten. Hard-to-reverse decisions also have an [ADR](adr/README.md) with their context, consequences and alternatives; the others live here only.

| # | Date | Decision | Why |
|---|---|---|---|
| D1 | 2026-12-08 | Requirements are spec-driven: PRD-000 holds the business need (no separate BRD), one PRD per milestone (plan + capabilities), OpenSpec changes cite capability identifiers. | One place per kind of fact; agents link instead of copying ([PRD guide](prd/README.md)). |
| D2 | 2026-12-08 | The console is a web app running in the cluster it manages ([ADR-0001](adr/ADR-0001-web-console-in-the-cluster.md)). | Nothing to install, like Kudu; in-cluster access to the API server. |
| D3 | 2026-12-08 | The console acts on the cluster as the signed-in user, with two custom roles ([ADR-0002](adr/ADR-0002-act-as-the-signed-in-user.md)). | No widened rights, person-level audit; built-in AKS roles do not fit ([verification V3](verification.md)). |
| D4 | 2026-12-08 | The Kubernetes API is the only source of truth; Function apps carry the label `functions-console/app` ([ADR-0003](adr/ADR-0003-kubernetes-api-is-the-source-of-truth.md)). | No stale copy, permissions enforced by the cluster. |
| D5 | 2026-12-08 | The backend is Python 3.13 with FastAPI ([ADR-0004](adr/ADR-0004-python-fastapi-backend.md)). | The repository's toolchain; WebSocket streaming. |
