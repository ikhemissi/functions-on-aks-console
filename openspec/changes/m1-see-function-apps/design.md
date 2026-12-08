# Design

## Context

The repository holds the generated skeleton only: a Terraform root with monitoring and Key Vault, no cluster, no code. The design applies [ADR-0001](../../../docs/adr/ADR-0001-web-console-in-the-cluster.md) (web app in the cluster), [ADR-0002](../../../docs/adr/ADR-0002-act-as-the-signed-in-user.md) (act as the user, two custom roles), [ADR-0003](../../../docs/adr/ADR-0003-kubernetes-api-is-the-source-of-truth.md) (Kubernetes API only, label `functions-console/app`) and [ADR-0004](../../../docs/adr/ADR-0004-python-fastapi-backend.md) (Python 3.13, FastAPI).

## Goals / Non-Goals

**Goals:**

- Every acceptance criterion of [PRD-001 capabilities](../../../docs/prd/PRD-001-see-capabilities.md) checked in the deployed sample.
- The on-behalf-of exchange to the AKS API server proven first (verification V4): the whole design depends on it.

**Non-Goals:**

- Any write to the cluster (M2), shells and files (M3), the workbook (M4).
- Private API server or private console address.

## Decisions

Reversible choices, each to become a D-line in `docs/DECISIONS.md` once confirmed (proposed defaults; open decisions of PRD-001 included).

| # | Decision | Alternatives | Why |
|---|---|---|---|
| D1 | AKS Standard tier Free, one system node pool of 2 small nodes, managed KEDA add-on, Workload Identity, Azure RBAC for Kubernetes, local accounts disabled | AKS Automatic | Smallest cluster that shows the pattern; Automatic's fit is to check (it includes KEDA by default) |
| D2 | One namespace per sample app (`orders`, `invoices`, `reports`), the console in `functions-console` | One shared namespace | Shows per-namespace roles (P001-C01-AC2) and per-app cost later (PRD-004) |
| D3 | Sample apps in Python, isolated containers from the Functions base image, `invoice-worker` on a Storage queue with identity-based connection | .NET isolated | One language in the repository (PRD-001 open decision) |
| D4 | Console address: public ingress (application routing add-on) with a managed TLS certificate, sign-in enforced by the app | Private ingress | Reachable by any reader of the sample (PRD-001 open decision) |
| D5 | Front end: server-rendered HTML (Jinja2) plus HTMX and a small script for WebSocket log streaming; no SPA build | React SPA | No second toolchain; readable in an afternoon |
| D6 | Sign-in with MSAL (authorization code flow, confidential client using a federated credential of the console's workload identity, no client secret); tokens kept server-side in an encrypted session cookie | Easy Auth-style proxy (oauth2-proxy) | One component; the app needs the user's token for the on-behalf-of exchange anyway |
| D7 | Status rules: *Running* (ready = desired > 0), *Idle* (desired = 0 with a `ScaledObject`), *Starting*, *Failing* (any container waiting with `ImagePullBackOff`, `CrashLoopBackOff`, `ErrImagePull`, or ready < desired for over 2 minutes) | Kubernetes conditions shown raw | Plain words for developers (P001-C02) |
| D8 | Logs: Kubernetes `pods/log` with `follow`, one stream per instance merged server-side, pushed over a WebSocket; previous logs with `previous=true`, last 500 lines | Container Insights queries | Live within seconds without extra cost; history is M4 |

## Risks / Trade-offs

- **On-behalf-of to the AKS API server** [Inference] may need a specific app registration setup or not be supported for this audience: verified in task 2.1 before any page is built; fallback is a new ADR, not a silent change.
- **Custom role data actions** for pod logs and KEDA objects [Unknown]: verified in task 1.3 with a test user.
- **Public console address:** sign-in is enforced by the app; a failure there exposes nothing, since every call to the cluster carries the user's token (no console rights).
- **API server load:** each page reads the API; measured in task 6.2 (expected negligible at three apps).

## Measurements

To be filled during apply: KEDA scale-out time from zero (P001-C03-AC3), log latency (P001-C04-AC1), page load times.
