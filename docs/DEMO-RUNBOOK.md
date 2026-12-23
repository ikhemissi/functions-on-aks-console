# Demo runbook

A step-by-step script to show the sample, written so that someone else can run it.

**Status:** final for milestone 3; milestone 1's steps walked through with the owner on 2026-12-11 ([V17](verification.md)), milestone 2's on 2026-12-15 and 2026-12-16 ([V20](verification.md)–[V24](verification.md)), milestone 3's on 2026-12-16 and 2026-12-17 ([V25](verification.md)–[V27](verification.md)).

## Before the demo (about 20 minutes)

- [ ] Environment provisioned (`azd provision`, see the README's quick start).
- [ ] Bastion session open for the demo's length plus one hour: `infra/scripts/bastion-up.sh 3` (about 11 minutes).
- [ ] Tunnel open in its own terminal: `infra/scripts/bastion-tunnel.sh`; then `ssh -F .azure/<environment>/ssh/config jumpbox` works.
- [ ] Console open for the whole demo: `infra/scripts/keep-console-open.sh` in its own terminal (it renews the tunnel's one-hour SSH certificate every 50 minutes); `http://localhost:8400` shows the sign-in.
- [ ] On the jumpbox, signed in (`az login`) and the sample deployed (`azd deploy --all`); `invoice-worker` scaled to zero (`kubectl -n invoices get pods` shows none).
- [ ] For steps 7–14: the test users exist (`infra/scripts/create-test-users.sh`, with the Authentication Administrator role active for the Temporary Access Pass); a private window for the reader.

## Steps

| # | Do | Show | Say |
|---|---|---|---|
| 1 | From the laptop: `az network public-ip list -g <resource group> -o table`; `az aks show … --query apiServerAccessProfile` | Two public IPs attached to nothing; a private cluster | Nothing takes traffic from the internet; operators come in through Bastion, opened for this session only |
| 2 | On the jumpbox: `kubectl get deploy -A -l functions-console/app` | Three Function apps in three namespaces, `invoice-worker` at 0/0 | A Function app is a Deployment with one label: that is all the console needs |
| 3 | `infra/scripts/send-sample-traffic.sh 10` | Ten orders accepted, each with an id and a total | `orders-api` queues an invoice request for each order, with its own workload identity: no key anywhere |
| 4 | `kubectl -n invoices get pods -w` | `invoice-worker` instances appear within about 25 seconds | KEDA reads the queue with the app's identity and scales it from zero |
| 5 | `kubectl -n invoices logs deploy/invoice-worker` | One "Invoice INV-…" line per order | The work is done; next, the same views without `kubectl` |
| 6 | `http://localhost:8400`, sign in | The three apps with their statuses and triggers; open `invoice-worker`: on Overview its function, KEDA scaling and instances; on Settings its settings with secrets masked | The same views as Kudu, without `kubectl`; the console reads everything with your own token, so it shows only what your roles allow |
| 7 | On the jumpbox: `infra/scripts/send-orders-steadily.sh start 600`; in the console, `orders-api`: Scaling to 2, Save scaling; then Restart | The instances replaced one at a time | One instance keeps serving while the other restarts |
| 8 | `infra/scripts/send-orders-steadily.sh report` | Every order answered 201, no failure | A restart from the console, with no failed order |
| 9 | `invoice-worker`: maximum 20, Save scaling | The page shows maximum 20 | KEDA applies it at once; the app's next deployment brings back its manifest's limits |
| 10 | `orders-api`: add `ORDERS_DISCOUNT_PERCENT=5` under *Settings set in the console*, Save and restart; then on the jumpbox `azd deploy orders-api` | The setting in the settings table, still there after the deploy | Settings set here live in a ConfigMap the console owns, so the pipeline's deploy keeps them |
| 11 | `orders-api`: History; then the private window, signed in as the test reader, `orders-api` | The deploy, the settings change and the restart as their own revisions; for the reader, the same buttons disabled | Each change is a revision; what you may change follows your role on the namespace, and the cluster's audit log shows each change under the person's name |
| 12 | `orders-api` → the Console button on an instance's row: `ls /home/site/wwwroot`, then `for i in 1 2 3 4 5; do date; sleep 2; done`, then `tail -f /dev/null` and Ctrl+C | The app's files; the dates one by one as they come; `tail` stopped at once | Kudu's CMD console, as you: each command, and each stop, is one call in the cluster's audit log under your name |
| 13 | Files → `host.json` (download); Environment; Processes | The file; the runtime variables, secret ones masked; the processes refreshing | Browse and download only: an instance's files are replaced at its next restart |
| 14 | The private window, as the test reader: `orders-api` → Console | "…need the Functions console debugger role on this namespace" | A shell reaches every secret of the instance, so it has its own role, separate from restarts and settings |
| 15 | `orders-api` → "Usage, errors and cost"; Usage tab, then `invoice-worker` | The workbook opens on `orders` / `orders-api`; executions and p50/p95 per function per hour; `invoice-worker`'s running instances step up from 0 when orders arrive | Usage comes from the apps' own telemetry, sent with their identities, no key; the console only links to it |
| 16 | Errors tab | Failures grouped by message; restarts with their reason | The questions after an incident, answered per app |
| 17 | Cost tab, time range "Last 7 days" | Cost per app per day and "shared", adding up to the cluster's cost | Each app's share of the cluster by the CPU and memory it requests, no paid add-on; a Cost Management "too many requests" error goes away with a refresh |

## If something fails

- **A new instance stays on "not placed on a node yet: no node has enough free CPU":** the nodes are full; the sample apps replace instances in place (D35), so this means another workload grew (for example `invoice-worker` scaled out by queued invoices): wait for it to scale in, or add a node.

- **The page stops answering:** the session may have ended (the reaper removes Bastion at its time): `infra/scripts/bastion-up.sh 2`, then `keep-console-open.sh` again.
- **The log page of `invoice-worker` says no instance is running:** it is scaled to zero; step 3's orders start instances, and the page switches to streaming by itself.
- **The session ended:** `infra/scripts/bastion-up.sh 2` starts a new one, or `infra/scripts/bastion-extend.sh 1` moves the end of the current one.
- **The Cost tab says "Too many requests":** Cost Management limits how often it answers; refresh after a minute.
- **No instance appears in step 4:** check the ScaledObject with `kubectl -n invoices describe scaledobject invoice-worker` (its `Ready` condition and events).
