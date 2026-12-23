<div align="center">

# Functions on AKS console: Kudu-style tools for Azure Functions hosted on Kubernetes

**See, manage and debug Azure Functions running on AKS the way Kudu does on App Service (apps, logs, config, restarts, a debug console) with an Azure Monitor workbook for usage, errors and cost; deployed with azd and Terraform.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square)](LICENSE)
[![IaC: Terraform](https://img.shields.io/badge/IaC-Terraform-623CE4?style=flat-square&logo=terraform)](infra)
[![Deploy: azd](https://img.shields.io/badge/deploy-azd-0078D4?style=flat-square)](azure.yaml)

[**Why**](#why-this-sample) · [**How it works**](#how-it-works) · [**Quick start**](#quick-start) · [**Cost**](#cost) · [**Documentation**](#documentation)

</div>

> **Status (2026-12-23):** milestones 1 See, 2 Manage, 3 Debug and 5 Design are delivered and checked on the private cluster; since 2026-12-21 the instance console streams its output and stops a command with Stop or Ctrl+C ([V37](docs/verification.md)). Milestone 4 Observe is deployed and checked except one view: telemetry without keys, errors per app, a day of usage per function and the workbook opened on the app are checked ([V28](docs/verification.md), [V29](docs/verification.md), [V32](docs/verification.md), [V34](docs/verification.md), [V38](docs/verification.md)); the cost per app needs a week of data and is checked from 2026-12-25 ([PRD-004](docs/prd/PRD-004-observe.md)).

![A developer's browser signs in with Microsoft Entra ID and reaches the console through an Azure Bastion tunnel, opened per session, and the console's internal address; nothing in the virtual network takes inbound traffic from the internet. The console, a Kudu-style web app in the private AKS cluster with no rights of its own, exchanges the user's token on their behalf with Entra ID, using its service account's federated token (no secret), and calls the private API server as the user, where three Azure RBAC custom roles (reader, operator, debugger) decide whether the user reads, restarts, scales, changes settings or opens a shell in the Function apps orders-api (HTTP), invoice-worker (Storage queue) and nightly-report (timer). The apps send their telemetry to Azure Monitor with Entra authentication through their workload identities; Container Insights records their instances and restarts; a workbook shows usage, errors and cost per app. Azure Monitor keeps public ingestion with Entra authentication only.](docs/overview.svg)

## Why this sample

Teams running Azure Functions on App Service use Kudu to see their apps, stream logs, read settings, restart and open a debug console. When the same Function apps run as containers on Azure Kubernetes Service (AKS), scaled by KEDA, each of those tasks needs `kubectl`, knowledge of Kubernetes objects and cluster credentials. This sample shows a small web console that gives developers those views for Functions on AKS, inside a private network, using only the rights each person already has on the cluster.

## What it shows

- **A console that acts as the signed-in user:** it exchanges the user's Entra token for one the AKS API server accepts (on-behalf-of, no client secret), so the cluster authorises and audits every call as that person, and the console's own identity has no rights ([V4](docs/verification.md)).
- **Function apps in plain words:** the console lists the Deployments labelled `functions-console/app`, with a status a developer understands (Running, Idle, Starting, Failing with its reason), the functions and triggers their team declares on the Deployment ([D51](docs/DECISIONS.md)), their instances, their KEDA scaling and their settings, secret values masked and never read (offline tests, [V1](docs/verification.md)).
- **A Kudu-style log stream:** the logs of every instance of an app in one view, new instances joining as they start, and the last lines before a restart; the streams to the cluster close as soon as the page closes ([V11](docs/verification.md), [V12](docs/verification.md)).
- **Changes as the user, where their role allows:** restart an app (instances replaced one at a time; no failed order under one order a second, [V21](docs/verification.md)), change its KEDA scaling limits (applied in under a second, reset by the next deployment, [V22](docs/verification.md)), add settings that survive the app's deployments ([V23](docs/verification.md), [ADR-0006](docs/adr/ADR-0006-console-owned-settings.md)) and read its deployment history ([V24](docs/verification.md)); a reader sees the same buttons disabled ([V20](docs/verification.md)).
- **A look inside an instance, Kudu style:** a command console (one command at a time, its output streamed as it comes, up to 5 minutes and 1 MB each, 30 seconds without JavaScript, stopped with Stop or Ctrl+C, closed after 10 minutes unused; [V36](docs/verification.md), [V37](docs/verification.md)), a file browser with downloads up to 100 MB, the actual environment with values that may come from Secrets masked, and the processes; only for people with a separate debugger role, since a shell reaches everything in the instance ([V25](docs/verification.md)–[V27](docs/verification.md), [ADR-0007](docs/adr/ADR-0007-debugger-role-for-exec.md)).
- **Usage, errors and cost per app:** the apps send their Functions telemetry to Application Insights with Entra authentication through their workload identities, no key ([V28](docs/verification.md)); an Azure Monitor workbook, opened from the console's app page on that app ([V34](docs/verification.md)), groups an app's failures by message and lists its restarts with their reason ([V29](docs/verification.md)); its executions and p50/p95 durations per function per hour and its instances over time come from a day of data, zero instances shown as 0 rather than a gap ([V32](docs/verification.md), [V38](docs/verification.md)); the cost of each app (the cluster's cost split by requested CPU and memory) is expected after a week of data ([V30](docs/verification.md), [D44](docs/DECISIONS.md)).
- **A modern, ergonomic console:** a Material 3-inspired look in light and dark, a summary of the apps with the failing one first, two tabs per app (Overview, Settings), dialogs that say what a change will do, Console and Files on each instance row, a terminal-like console with a red Stop and a running timer, and a filterable log stream; plain CSS and a little JavaScript, nothing loaded from the internet. Checked on the cluster with the owner; text contrast at least 4.5:1 in both themes ([V31](docs/verification.md), [V37](docs/verification.md), [D48](docs/DECISIONS.md), [D49](docs/DECISIONS.md), [D55](docs/DECISIONS.md), [D56](docs/DECISIONS.md)).
- **An audit trail of people, not of the console:** every read and change the console makes appears in the cluster's audit log under the person's name ([V13](docs/verification.md), [V21](docs/verification.md)).
- **Functions on AKS without keys:** three sample apps reach their storage with Workload Identity, and KEDA scales the queue worker from zero ([V7](docs/verification.md)).
- **Private only:** a private cluster, private endpoints with public access off, and operators who work from a jumpbox reached through Azure Bastion, opened on demand ([V8](docs/verification.md), [ADR-0005](docs/adr/ADR-0005-private-only.md)).

The scenario is fictional: Tailwind Traders runs `orders-api` (HTTP), `invoice-worker` (Storage queue, scaled by KEDA to zero) and `nightly-report` (timer) on one cluster.

| The app list | An app's page | An instance's console |
|---|---|---|
| [![The app list: three apps with their status, trigger, namespace, instances and image tag; a summary above with 3 apps, 2 instances running, 0 failing.](docs/images/console-app-list.png)](docs/images/console-app-list.png) | [![The page of orders-api: status, image tag, Logs, History, Usage, errors and cost, and Restart in the header; the Overview tab with its function create_order (HTTP POST /api/orders), its scaling and its instance.](docs/images/console-app-page.png)](docs/images/console-app-page.png) | [![The console of an orders-api instance after ls -la and python --version, each with its output and exit code, and the prompt for the next command.](docs/images/console-instance-console.png)](docs/images/console-instance-console.png) |

Screenshots taken on the sample's cluster on 2026-12-19, the signed-in user replaced by a fictional one; they predate the Console and Files buttons on each instance row and the streamed console's Stop button ([D55](docs/DECISIONS.md), [D56](docs/DECISIONS.md)).

## How it works

The console runs in the cluster it manages. Each arrow goes from the caller to what it calls, with the identity it uses.

```mermaid
flowchart LR
    user(["Developer's browser"]) -->|"Bastion tunnel, Entra sign-in"| console["Console (FastAPI, AKS pod)"]
    console -->|"federated token of its service account, on-behalf-of the user"| entra["Microsoft Entra ID"]
    console -->|"the user's AKS token"| api["AKS API server (private)"]
    api --> apps["orders-api · invoice-worker · nightly-report"]
    keda["KEDA (AKS add-on)"] -->|"invoice-worker's workload identity"| queue["Storage queue (private endpoint)"]
    apps -->|"workload identities"| storage["Storage account (private endpoint)"]
    apps -->|"telemetry, workload identities (Entra)"| monitor["Azure Monitor: Application Insights, Container Insights, workbook"]
    user -->|"Usage, errors and cost link, Azure portal"| monitor
```

- **People** sign in to the console with Entra ID; the console keeps their tokens in its memory and sends the browser only a random session id.
- **The console** proves it is its app registration with the federated token of its Kubernetes service account, exchanges the user's token on their behalf, and calls the API server with the result ([ADR-0002](docs/adr/ADR-0002-act-as-the-signed-in-user.md)). Three custom roles, *Functions console reader*, *operator* and *debugger*, give people what the console needs, per namespace ([ADR-0007](docs/adr/ADR-0007-debugger-role-for-exec.md)).
- **The sample apps** use one workload identity each for their host storage, the `invoices` queue and their telemetry to Application Insights; KEDA reads the queue with `invoice-worker`'s identity.
- **Observability** lives in Azure Monitor, not in the console: Container Insights (pods, events and requested resources of the app namespaces only) and Application Insights feed a workbook; the console only links to it, through a URL template a company can point at its own tool ([D45](docs/DECISIONS.md), [D46](docs/DECISIONS.md)).

## What runs where

| Folder | What it holds |
|---|---|
| `services/console/` | The console: FastAPI, Jinja2 pages with their CSS, icons and small scripts (`static/`), MSAL sign-in, a Kubernetes client per request; its tests run against a fake API server and a fake exec |
| `services/sample-apps/` | The three Python Function apps, their Dockerfiles and Kubernetes manifests |
| `functions/bastion-reaper/` | The .NET function that ends Bastion sessions past their time |
| `infra/` | One Terraform root: network, private cluster, private endpoints, roles, the console's identity, the jumpbox, Container Insights and the workbook (`infra/workbooks/`); azd hooks and scripts |
| `docs/` | Requirements (PRDs), ADRs, decisions, verification, the demo runbook |
| `openspec/` | Specs and changes (OpenSpec) |

## Quick start

Prerequisites:

- An Azure subscription where you can create role assignments, and an Entra tenant where you can register an application and grant admin consent (the console's permission to call the AKS API on users' behalf).
- On your machine: Azure CLI, azd, Terraform 1.15 or later, and Docker: azd checks for it before it plans, as the services build their images locally (on the jumpbox). With Podman only, see the pitfall in [AGENTS.md](AGENTS.md).

```bash
az login && azd auth login
azd env new funcaks-console --location francecentral
azd env set RESOURCE_TAGS "key=value,key=value"   # tags your tenant's policies require, if any
azd hooks run preprovision                        # remote state backend: once before the first preview
azd provision --preview                           # read the plan
azd provision                                     # about 14 minutes: network, private cluster, private endpoints, jumpbox
```

Everything that talks to the private cluster or the private registry runs on the jumpbox:

```bash
infra/scripts/bastion-up.sh 4                     # Bastion and the jumpbox's outbound access for 4 hours (about 11 minutes)
az vm run-command invoke -g <resource group> -n <jumpbox> --command-id RunShellScript \
  --scripts @infra/scripts/jumpbox-install-build-tools.sh    # Docker, .NET 10, uv: once
infra/scripts/bastion-tunnel.sh                   # in a second terminal: SSH through Bastion, with your Entra identity
ssh -F .azure/<environment>/ssh/config jumpbox
# on the jumpbox: clone the repository, copy .azure/<environment>/, `az login`, then
azd deploy --all                                  # builds the images there and deploys the apps and the reaper
```

`infra/scripts/send-sample-traffic.sh 10` (on the jumpbox) sends ten orders through the sample apps. Then open the console as in [Daily use](#daily-use).

End the session with `infra/scripts/bastion-down.sh`, or let the reaper do it when its time is up.

### Settings

Set with `azd env set <name> <value>` before `azd provision`; each one is a variable of the Terraform root (`infra/main.tfvars.json`).

| Setting | Default | What it changes |
|---|---|---|
| `AKS_AUDIT_LOG_CATEGORY` | `kube-audit` | Which AKS audit log goes to Log Analytics (table `AKSAudit` or `AKSAuditAdmin`), so that every call the console makes on a user's behalf shows the person ([`infra/aks-audit.tf`](infra/aks-audit.tf)) |
| `AKS_NODE_VM_SIZE` | `Standard_D2as_v7` | The cluster's node size; pick one the subscription offers in the region |
| `AKS_NODE_COUNT` | `2` | The number of nodes; set `3` when Microsoft Defender for Containers is on in the subscription, whose agents with Container Insights' leave no room for the apps on two nodes ([D47](docs/DECISIONS.md)) |
| `CONSOLE_LOCAL_PORT` | `8400` | The port of `http://localhost:<port>` where `infra/scripts/open-console.sh` serves the console (the registered redirect URI follows it) |
| `RESOURCE_TAGS` | none | Tags your tenant's policies require, as `key=value,key=value` |

**Choosing the audit log** ([monitor AKS](https://learn.microsoft.com/en-us/azure/aks/monitor-aks)):

| | `kube-audit` (default) | `kube-audit-admin` |
|---|---|---|
| What it records | Every call to the API server, reads (get, list, watch) included | Only calls that change something (create, update, patch, delete, exec) |
| The console's calls it shows | All of them: every page, log stream and settings read, under the person's name | Only changes: restarts, scaling, edits and shells (milestones 2 and 3); the read-only pages of milestone 1 leave no trace |
| Volume and cost | Higher: most records come from the cluster's own components (controllers, kubelets, KEDA, add-ons), around the clock, whether or not anyone uses the console. Measured on the idle sample: 1.37 GB a day, about $114 a month at the francecentral list price ([V33](docs/verification.md)) | Lower, and the option Microsoft recommends for cost (not measured yet) |
| When to choose it | When you must answer "who looked at this app's settings or logs" | When auditing changes is enough |

Either way, the cost runs while the cluster runs and the setting is on, not while the console is used: it is a setting of the cluster, not of the console. Change it with `azd env set AKS_AUDIT_LOG_CATEGORY kube-audit-admin`, then `azd provision --preview` and `azd provision`.

## Daily use

1. `infra/scripts/bastion-up.sh 2`: a Bastion session for two hours (about 11 minutes to create; the reaper removes it afterwards).
2. `infra/scripts/keep-console-open.sh`, in its own terminal: SSH to the jumpbox through Bastion with your Entra identity, and `http://localhost:8400` forwarded to the console; it renews the tunnel's one-hour certificate by itself.
3. Open `http://localhost:8400` and sign in: you see the Function apps your roles allow, their status, instances, scaling and settings, and from an app's page its live logs ([V9](docs/verification.md), [V11](docs/verification.md)); with the operator role, also Restart, Save scaling, Save and restart (settings) and the History page ([V20](docs/verification.md)–[V24](docs/verification.md)); with the debugger role, Console, Files, Environment and Processes for each instance ([V25](docs/verification.md)–[V27](docs/verification.md)); and from an app's page, "Usage, errors and cost" opens the workbook in the Azure portal ([V30](docs/verification.md)).

Give developers the *Functions console reader* role on their namespaces (`<cluster id>/namespaces/<name>`), the *Functions console operator* role where they may also restart, scale and edit settings, and the *Functions console debugger* role where they may run commands and read files in instances (it can read every value the instance holds, Secrets included); the console shows and does nothing more than those roles allow. To read the workbook, people need *Log Analytics Reader* on the workspace and, for the cost, *Cost Management Reader* on the subscription: Azure roles, not cluster roles.

## Design notes

- **The console has no rights of its own on the cluster.** Every page reads the Kubernetes API with the signed-in user's token, so a user without a role sees an explanation, not someone else's data ([ADR-0002](docs/adr/ADR-0002-act-as-the-signed-in-user.md), [D13](docs/DECISIONS.md)).
- **The Kubernetes API is the only source of truth.** No database: a Function app is a Deployment carrying the label `functions-console/app` ([ADR-0003](docs/adr/ADR-0003-kubernetes-api-is-the-source-of-truth.md)).
- **Private only, with one exception.** Monitoring ingestion stays on public endpoints with Entra authentication only; an Azure Monitor Private Link Scope can be added without changing the console ([ADR-0005](docs/adr/ADR-0005-private-only.md)).
- **Settings set in the console live in a ConfigMap the console owns** (`<app>-console-settings`, read by the app through `envFrom`), so the app's own deployment never overwrites them; settings from the deployment and from Secrets stay read-only ([ADR-0006](docs/adr/ADR-0006-console-owned-settings.md)).
- **Restarts replace instances in place.** The sample apps roll out with `maxSurge: 0, maxUnavailable: 1`: on the small sample cluster an extra instance had no room (CPU requested at 94–99 %), and a restart waited 4 minutes for it; restart with two instances so that one keeps serving ([D35](docs/DECISIONS.md), [V21](docs/verification.md)).
- **Observability in a workbook, not in the console.** The Kubernetes API holds no history, so usage, errors and cost need a monitoring backend anyway; the console keeps its rights (the AKS API only) and links to the workbook ([D45](docs/DECISIONS.md)). Cost per app is the cluster's cost split by each app's requested CPU and memory, without the AKS cost analysis add-on and its Standard tier ([D44](docs/DECISIONS.md)).
- **A console without a build step.** Its look is Material 3-inspired CSS, icons vendored as SVG and a little vanilla JavaScript; forms still post without JavaScript, so the change guard is unchanged ([D48](docs/DECISIONS.md)).
- **Each console command, and each stop, is one call as the user.** A command runs in its own process group and streams its output to the page; Stop, Ctrl+C or the 5-minute limit send an interrupt, then a kill, as separate execs, so the command ends in the instance and the audit log shows who stopped it ([D52](docs/DECISIONS.md), [D53](docs/DECISIONS.md), [V36](docs/verification.md)).
- **KEDA objects need a broad permission.** Azure has no data action per custom resource kind, so the console's roles read custom resources in their scope; an ABAC condition on the assignment can narrow them (in preview) ([D7](docs/DECISIONS.md), [V5](docs/verification.md)).

## Tech stack

| Technology | Role | Version (checked 2026-12-23) |
|---|---|---|
| Azure Kubernetes Service, private cluster, Azure CNI Overlay | Runs the console and the Function apps | 1.36.6, Free tier |
| KEDA, AKS managed add-on | Scales `invoice-worker` on its queue | add-on version of AKS 1.36 |
| Azure Functions host, Python worker | The sample apps | image `mcr.microsoft.com/azure-functions/python:4-python3.13`, host 4.1055 (2026-12-18) |
| Azure Monitor: Log Analytics, Application Insights, Container Insights, workbooks | Telemetry, audit log, instances and the usage, errors and cost workbook | — |
| Python, FastAPI, MSAL, Kubernetes client | The console | 3.13, 0.166, 1.39, 37.0 |
| Azure Bastion Standard, Flex Consumption (.NET 10) | Operator access on demand, the session reaper | — |
| Terraform, azurerm, azd | Infrastructure | 1.15.8, 4.81, 1.40–1.41 |

## Documentation

| Document | Content |
|---|---|
| [Product requirements](docs/prd/README.md) | The product overview, then per milestone the plan and the capabilities |
| [Architecture decision records](docs/adr/README.md) | The hard-to-reverse decisions, with context and alternatives |
| [Decisions](docs/DECISIONS.md) | Each design choice and why |
| [Specs](openspec/) | OpenSpec changes and the specs of the delivered capabilities |
| [Verification](docs/verification.md) | What was checked, how and when |
| [Demo runbook](docs/DEMO-RUNBOOK.md) | How to show the sample live |
| [Security](SECURITY.md) | How to report a vulnerability, and how to use the sample safely |
| [AGENTS.md](AGENTS.md) | How the sample is built, for people and coding agents |

## Versions and preview notes

- Narrowing the console's custom-resource permission to KEDA's objects uses ABAC conditions on AKS role assignments, in preview on 2026-12-10 ([Microsoft Entra ID authorization for the Kubernetes API](https://learn.microsoft.com/en-us/azure/aks/entra-id-authorization)); the sample does not use them yet.
- Opening the workbook on a given app from a link: the console's link passes the namespace and app through the portal's `NotebookParams` input, which Microsoft Learn did not document on 2026-12-19 and which a [Workbooks team answer](https://stackoverflow.com/questions/69456152/how-to-pass-workbook-parameters-in-the-url-to-an-azure-monitor-workbook) describes; if the portal stops taking it, the workbook opens on its first app and the user picks one ([V34](docs/verification.md), [D54](docs/DECISIONS.md)).
- The test subscription did not offer `Standard_D2s_v5` for AKS in `francecentral`; the default node size is `Standard_D2as_v7` (`AKS_NODE_VM_SIZE`) ([V6](docs/verification.md)).

## Clean up

End any Bastion session (`infra/scripts/bastion-down.sh`), then `azd down --purge` deletes the resource group and everything in it, the console's app registration and its custom roles.

## Cost

Not measured as a whole yet ([V2](docs/verification.md)). The two largest items on the idle sample, at list price in `francecentral`: the nodes, about $78 a month each ([D47](docs/DECISIONS.md)), then the cluster's `kube-audit` log, 1.37 GB a day, about $114 a month ([V33](docs/verification.md)); `AKS_AUDIT_LOG_CATEGORY=kube-audit-admin` is the first saving to consider, at the price of no audit of reads. What runs all the time: three `Standard_D2as_v7` nodes in the verified environment (two by default; the third leaves room for Defender for Containers, enabled there by policy, [D47](docs/DECISIONS.md)), a Premium container registry, private endpoints, the storage accounts, Log Analytics (1.43 GB a day on the idle sample: the cluster's audit log 1.37 GB, see [Settings](#settings); Container Insights 0.024 GB and Application Insights 0.033 GB, about $2 and $3 a month at list price, [V33](docs/verification.md)) and a deallocated jumpbox; Azure Bastion Standard and its NAT Gateway are billed only during a session.

## License

[MIT](LICENSE)
