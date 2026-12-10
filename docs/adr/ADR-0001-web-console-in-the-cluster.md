# ADR-0001 — The console is a web app running in the cluster it manages

**Status:** accepted, access amended by [ADR-0005](ADR-0005-private-only.md) · **Date:** 2026-12-08 (accepted 2026-12-09)

## Context

The users are developers who know Azure Functions but not Kubernetes ([PRD-000](../prd/PRD-000-product-overview.md)); Kudu, which they know, is a web site next to the app. The console must stream logs and open shells (P001-C04, P003-C01), which need a long-lived connection to the cluster's API server. Options considered: a web app, a `kubectl` plugin, a VS Code extension; and for a web app, where it runs.

## Decision

The console is a web application deployed as a workload in the AKS cluster it manages: one console per cluster, reached at an HTTPS address with Entra sign-in, deployed by the sample's `azd up` next to the Function apps.

## Why hard to reverse

The form decides the whole user interface, the sign-in flow ([ADR-0002](ADR-0002-act-as-the-signed-in-user.md)), how the console reaches the API server (in-cluster address, network policies) and how it is deployed and upgraded. Moving to a CLI or an extension, or out of the cluster, means rewriting the front end and the connection to the cluster and redeploying the infrastructure.

## Consequences

- Nothing to install for users; a link is enough, as with Kudu.
- The console reaches the API server from inside the cluster, so a private API server needs no extra network path.
- The console shares the cluster's fate: when the cluster is down, so is the console (the workbook of M4 stays available in Azure Monitor).
- The sample needs an ingress with TLS and an Entra app registration.

## Alternatives

| Option | Why not |
|---|---|
| `kubectl` plugin | Users still need a kubeconfig and a terminal; the problem stated in PRD-000 remains |
| VS Code extension | Requires VS Code; not usable by an on-call engineer from any browser |
| Web app outside the cluster (Azure Container Apps, App Service) | A second hosting platform to run and secure, and a network path to a private API server |
