<div align="center">

# Functions on AKS console: Kudu-style tools for Azure Functions hosted on Kubernetes

**See, manage and debug Azure Functions running on AKS the way Kudu does on App Service (apps, logs, config, restarts, a debug console) with an Azure Monitor workbook for usage, errors and cost; deployed with azd and Terraform.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square)](LICENSE)
[![IaC: Terraform](https://img.shields.io/badge/IaC-Terraform-623CE4?style=flat-square&logo=terraform)](infra)
[![Deploy: azd](https://img.shields.io/badge/deploy-azd-0078D4?style=flat-square)](azure.yaml)

[**Why**](#why-this-sample) · [**How it works**](#how-it-works) · [**Quick start**](#quick-start) · [**Cost**](#cost) · [**Documentation**](#documentation)

</div>

![A developer's browser signs in with Microsoft Entra ID and reaches the console through an Azure Bastion tunnel, opened per session, and the console's internal address; nothing in the virtual network takes inbound traffic from the internet. The console, a Kudu-style web app in the private AKS cluster with no rights of its own, exchanges the user's token on their behalf with Entra ID, using its service account's federated token (no secret), and calls the private API server as the user, where three Azure RBAC custom roles (reader, operator, debugger) decide whether the user reads, restarts, scales, changes settings or opens a shell in the Function apps orders-api (HTTP), invoice-worker (Storage queue) and nightly-report (timer). The apps send their telemetry to Azure Monitor with Entra authentication through their workload identities; Container Insights records their instances and restarts; a workbook shows usage, errors and cost per app. Azure Monitor keeps public ingestion with Entra authentication only.](docs/overview.svg)

## Why this sample

Teams running Azure Functions on App Service use Kudu to see their apps, stream logs, read settings, restart and open a debug console. When the same Function apps run as containers on Azure Kubernetes Service (AKS), scaled by KEDA, each of those tasks needs `kubectl`, knowledge of Kubernetes objects and cluster credentials. This sample shows a small web console that gives developers those views for Functions on AKS, inside a private network, using only the rights each person already has on the cluster.

## What it shows

- **Kudu for Functions on AKS:** the apps with plain-word statuses and their triggers, live logs, settings, restarts, scaling, history, and inside an instance a console, files, environment and processes.
- **A console with no rights of its own:** it acts as the signed-in person, so the cluster's Azure RBAC decides and its audit log names that person for every call ([how](#who-can-do-what)).
- **Usage, errors and cost per app** in an Azure Monitor workbook, one click from the app's page.
- **No keys and nothing public:** Entra ID for people, federated workload identities for the console and the apps, a private cluster reached through the network path you choose.

Each claim is checked on the sample's cluster: see [verification](docs/verification.md).

The scenario is fictional: Tailwind Traders runs `orders-api` (HTTP), `invoice-worker` (Storage queue, scaled by KEDA to zero) and `nightly-report` (timer) on one cluster.

| The app list | An app's page |
|---|---|
| [![The app list: three apps with their status, trigger, namespace, instances and image tag; a summary above with 3 apps, 2 instances running, 0 failing.](docs/images/console-app-list.png)](docs/images/console-app-list.png) | [![The page of orders-api: status, image tag, Logs, History, Usage, errors and cost, and Restart in the header; the Overview tab with its function create_order (HTTP POST /api/orders), its scaling, and its instance with Console, Files and a menu at the end of the row.](docs/images/console-app-page.png)](docs/images/console-app-page.png) |
| **An instance's console** | **An instance's files** |
| [![The console of an orders-api instance while sleep 30 runs: a red Stop button and "Running 0:01" next to the prompt.](docs/images/console-instance-console.png)](docs/images/console-instance-console.png) | [![The files of an orders-api instance in /home/site/wwwroot, with their sizes and modification times, each one a download link.](docs/images/console-instance-files.png)](docs/images/console-instance-files.png) |

Screenshots taken on the sample's cluster on 2026-12-23, the signed-in user replaced by a fictional one.

## How it works

The console runs in the cluster it manages. Each arrow goes from the caller to what it calls, with the identity it uses.

```mermaid
flowchart LR
    user(["Developer's browser"]) -->|"private network path (here a Bastion tunnel), Entra sign-in"| console["Console (FastAPI, AKS pod)"]
    console -->|"federated token of its service account, on-behalf-of the user"| entra["Microsoft Entra ID"]
    console -->|"the user's AKS token"| api["AKS API server (private)"]
    api --> apps["orders-api · invoice-worker · nightly-report"]
    keda["KEDA (AKS add-on)"] -->|"invoice-worker's workload identity"| queue["Storage queue (private endpoint)"]
    apps -->|"workload identities"| storage["Storage account (private endpoint)"]
    apps -->|"telemetry, workload identities (Entra)"| monitor["Azure Monitor: Application Insights, Container Insights, workbook"]
    user -->|"Usage, errors and cost link, Azure portal"| monitor
```

- **The sample apps** use one workload identity each for their storage, the `invoices` queue and their telemetry; KEDA reads the queue with `invoice-worker`'s identity.
- **Observability** lives in Azure Monitor, not in the console: Container Insights and Application Insights feed a workbook, which the console links to through a URL template a company can point at its own tool ([D45](docs/DECISIONS.md)).

### Sign-in: whose token reaches the cluster

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant C as Console (AKS pod)
    participant E as Microsoft Entra ID
    participant A as AKS API server
    B->>C: open the console
    C-->>B: redirect to sign in
    B->>E: the person signs in
    E-->>C: authorization code, exchanged for the person's token for the console
    C-->>B: cookie holding a random session id only
    C->>E: on-behalf-of: the person's token, plus the console's proof (its pod's service-account token)
    E-->>C: an AKS token issued to the person
    C->>A: every call, with the person's AKS token
    A-->>A: Azure RBAC checks the person's role, the audit log records the person
```

- **The browser never holds a token:** it gets an `httponly` cookie with a random session id; the person's tokens stay in the console's memory for the session (8 hours by default, `CONSOLE_SESSION_HOURS`; one replica, [D11](docs/DECISIONS.md)).
- **The console has no secret:** it proves it is its Entra app registration with the token Kubernetes mounts in its pod, trusted through a federated credential; nothing to store or rotate ([ADR-0002](docs/adr/ADR-0002-act-as-the-signed-in-user.md)).
- **The cluster sees the person, not the console:** the on-behalf-of exchange gives an AKS token issued to the person; the console's own identity has no role on the cluster ([V4](docs/verification.md)).
- **One-time admin consent** lets the console's app registration ask for AKS tokens on users' behalf.

### Who can do what

The AKS API server decides, with Azure RBAC; the console only shows what each answer allows. Three custom roles are assigned to people per namespace (scope `<cluster id>/namespaces/<name>`, [`infra/roles.tf`](infra/roles.tf)):

| Role | Can | Cannot |
|---|---|---|
| *Functions console reader* | See apps, instances, scaling, settings (Secret values masked), history, live logs | Change anything; read Secrets |
| *Functions console operator* | Reader, plus restart, change KEDA limits, save settings set in the console | Open a shell; read Secrets |
| *Functions console debugger* | Reader, plus run commands, browse files and see the environment and processes in an instance | Change the Deployment; files changed in an instance are lost at its next restart |

Before showing a button, the console asks the API server whether the person may use it (a self-subject access review); the API server's answer when the change is sent is what counts. Every change also carries a per-session token and is refused from another site's page (Origin check); so is every WebSocket.

### Risks, and how the sample limits them

| If… | Then… | Limited by |
|---|---|---|
| someone takes over the console pod | they can use the tokens of people signed in at that moment, within those people's roles, until their sessions end | no secret and no rights of its own; private network; sessions end after 8 hours or at sign-out |
| a session cookie is stolen | its holder acts as that person until the session ends | `httponly` cookie; the console is reachable only from the private network |
| another site tries to make a change through a signed-in browser | the change is refused | per-session change token and Origin check on forms and WebSockets |
| an operator uses the role outside the console (`kubectl`) | they can write any Deployment, ConfigMap or KEDA object of their namespaces, images included: the console offers fewer changes than the role allows | assign it per namespace, to the app's team; every change is in the audit log under their name |
| a debugger opens a shell | they can read everything the instance holds, Secrets included | a separate debugger role, per namespace; each command and each stop in the audit log with its text ([ADR-0007](docs/adr/ADR-0007-debugger-role-for-exec.md), [V26](docs/verification.md)) |
| the roles read KEDA objects | they can read every custom resource in their namespaces (Azure has no data action per kind) | an ABAC condition on the assignment can narrow it (preview, [D7](docs/DECISIONS.md)) |
| traffic crosses the private network | the sample's internal ingress serves plain HTTP; the browser reaches it through an encrypted SSH tunnel | for production, add TLS on the internal ingress |

With `AKS_AUDIT_LOG_CATEGORY=kube-audit` (the default), the audit log names the person for every read and change the console makes; with `kube-audit-admin`, for changes only ([Settings](#settings)).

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

List prices in `francecentral`, December 2026. The console itself costs little; most of the sample's bill is its demo cluster and access path.

**The console** runs on a cluster you already have:

| Item | About, per month | Basis |
|---|---|---|
| The console pod (50m CPU and 128 MiB requested, one replica) | $2 | Its share of a `Standard_D2as_v7` node ($0.107 an hour) by requested CPU and memory, the way the workbook splits cost |
| An internal ingress, only if the cluster has none: the AKS application routing add-on (two NGINX pods, 1 CPU requested) | $20 | The same split; requests measured on the sample's cluster on 2026-12-15 |
| Entra app registration, custom roles, the workbook | $0 | |
| The console's image | — | Kept in your existing container registry |
| The cluster's audit log in Log Analytics, optional | $114 with `kube-audit` on the idle sample, less with `kube-audit-admin` | A cluster setting, most of it from the cluster's own components, and nothing extra if your cluster already sends it ([V33](docs/verification.md)) |

**Reaching the private network** depends on what you already use: over ExpressRoute or a site-to-site VPN, nothing is added. The sample creates Azure Bastion on demand instead, with a jumpbox and a NAT Gateway for its outbound access, all billed only during a session: Bastion Standard $0.29 an hour and the jumpbox (`Standard_D2als_v7`) $0.094 an hour at list price; two sessions of about five hours in total on 2026-12-21 cost $3.84 for Bastion, $1.36 for the jumpbox and $0.76 for the NAT Gateway, about $1.20 a session hour (measured).

**The sample's demo environment** as a whole, three resource groups, actual cost from 19 to 22 December 2026: $25.15 a day, about $755 a month ([V39](docs/verification.md)). The largest items: the three nodes ($231 a month), Log Analytics ($126, mostly the audit log), Microsoft Defender for Cloud ($104, enabled by the test subscription's policy), the cluster's disks and the virtual network (about $70 each), the Premium container registry ($50) and the load balancer ($36). Over those days the workbook's split gave `orders-api` and `nightly-report` 1.4 % each of the cluster's $13.65 a day and `invoice-worker`, scaled to zero, nothing.

## License

[MIT](LICENSE)
