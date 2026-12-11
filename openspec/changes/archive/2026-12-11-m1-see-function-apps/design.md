# Design

## Context

The repository holds the generated skeleton only: a Terraform root with monitoring and Key Vault, no cluster, no code. The design applies [ADR-0001](../../../docs/adr/ADR-0001-web-console-in-the-cluster.md) (web app in the cluster), [ADR-0002](../../../docs/adr/ADR-0002-act-as-the-signed-in-user.md) (act as the user, two custom roles), [ADR-0003](../../../docs/adr/ADR-0003-kubernetes-api-is-the-source-of-truth.md) (Kubernetes API only, label `functions-console/app`) and [ADR-0004](../../../docs/adr/ADR-0004-python-fastapi-backend.md) (Python 3.13, FastAPI) and [ADR-0005](../../../docs/adr/ADR-0005-private-only.md) (private only).

## Goals / Non-Goals

**Goals:**

- Every acceptance criterion of [PRD-001 capabilities](../../../docs/prd/PRD-001-see-capabilities.md) checked in the deployed sample.
- The on-behalf-of exchange to the AKS API server proven first (verification V4): the whole design depends on it.

**Non-Goals:**

- Any write to the cluster (M2), shells and files (M3), the workbook (M4).

## Decisions

Reversible choices, each to become a D-line in `docs/DECISIONS.md` once confirmed (proposed defaults; open decisions of PRD-001 included).

| # | Decision | Alternatives | Why |
|---|---|---|---|
| D1 | AKS Free tier, private cluster in the sample's virtual network (ADR-0005), one system node pool of 2 × Standard_D2as_v7, managed KEDA add-on, Workload Identity, Azure RBAC for Kubernetes, local accounts disabled | AKS Automatic | Smallest cluster that shows the pattern; Automatic's fit is to check (it includes KEDA by default) |
| D2 | One namespace per sample app (`orders`, `invoices`, `reports`), the console in `functions-console` | One shared namespace | Shows per-namespace roles (P001-C01-AC2) and per-app cost later (PRD-004) |
| D3 | Sample apps in Python, isolated containers from the Functions base image, `invoice-worker` on a Storage queue with identity-based connection | .NET isolated | One language in the repository (PRD-001 open decision) |
| D4 | Console address: internal NGINX of the application routing add-on (internal load balancer); the sample opens it through a Bastion tunnel at `http://localhost:<port>`, the redirect URI registered for it | Public ingress with TLS (first design, withdrawn 2026-12-09) | ADR-0005: nothing public |
| D5 | Front end: server-rendered HTML (Jinja2) plus HTMX and a small script for WebSocket log streaming; no SPA build | React SPA | No second toolchain; readable in an afternoon |
| D6 | Sign-in with MSAL (authorization code flow for the console's own scope, then on-behalf-of for the AKS API, as in ADR-0002; confidential client using the federated token of the console's service account, no client secret); tokens kept server-side in memory, the cookie holds only a random session id; one replica | Easy Auth-style proxy (oauth2-proxy); authorization code for the AKS scope directly (owner chose on-behalf-of, 2026-12-09); tokens in an encrypted cookie (size, one more package) | One component; follows the accepted ADR; no token ever leaves the server |
| D7 | Status rules: *Running* (ready = desired > 0), *Idle* (desired = 0 with a `ScaledObject`), *Starting*, *Failing* (any container waiting with `ImagePullBackOff`, `CrashLoopBackOff`, `ErrImagePull`, or ready < desired for over 2 minutes) | Kubernetes conditions shown raw | Plain words for developers (P001-C02) |
| D8 | Logs: Kubernetes `pods/log` with `follow`, one stream per instance merged server-side, pushed over a WebSocket; previous logs with `previous=true`, last 500 lines | Container Insights queries | Live within seconds without extra cost; history is M4 |

## Risks / Trade-offs

- **On-behalf-of to the AKS API server:** verified in task 2.1 (V4), with the federated credential of the console's service account and admin consent for the AKS API's `user.read` scope.
- **Custom role data actions:** KEDA objects are reachable only through `customresources/*` (V5); whether `pods/read` covers pod logs is verified in task 1.3 with a test user.
- **Private network operations:** provisioning, deploying and the walkthrough run from the jumpbox through Bastion; azd's plan may hit the MSAL cache issue seen in the sibling spike (then plan with Terraform directly, `-parallelism=2`).
- **API server load:** each page reads the API; measured in task 6.2 (expected negligible at three apps).

## Measurements

| What | Result | Date |
|---|---|---|
| `azd provision` of the cluster, roles and console identity | 9 min 39 s | 2026-12-09 |
| `azd provision` of the private environment from scratch (100 resources) | 13 min 33 s | 2026-12-10 |
| `azd deploy --all` of the three sample apps (remote builds) | 10 min 10 s | 2026-12-09 |
| Log stream, 3 to 6 instances, 30 orders | all lines in one view, new instances joined without reload, under 5 s as observed (V11) | 2026-12-10 |
| invoice-worker from zero: first instance running after 10 queued orders | 11 s; 2 instances (5 messages each) | 2026-12-09 |
| On-behalf-of exchange and first API call, from a pod | succeeds; user seen by the API server; console's own token denied (HTTP 403) | 2026-12-09 |

To be filled during apply: KEDA scale-out time from zero (P001-C03-AC3), log latency (P001-C04-AC1), page load times.
