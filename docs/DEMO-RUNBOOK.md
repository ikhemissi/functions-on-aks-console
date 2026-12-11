# Demo runbook

A step-by-step script to show the sample, written so that someone else can run it.

**Status:** final for milestone 1, walked through with the owner on 2026-12-11 ([V17](verification.md)).

## Before the demo (about 20 minutes)

- [ ] Environment provisioned (`azd provision`, see the README's quick start).
- [ ] Bastion session open for the demo's length plus one hour: `infra/scripts/bastion-up.sh 3` (about 11 minutes).
- [ ] Tunnel open in its own terminal: `infra/scripts/bastion-tunnel.sh`; then `ssh -F .azure/<environment>/ssh/config jumpbox` works.
- [ ] Console open for the whole demo: `infra/scripts/keep-console-open.sh` in its own terminal (it renews the tunnel's one-hour SSH certificate every 50 minutes); `http://localhost:8400` shows the sign-in.
- [ ] On the jumpbox, signed in (`az login`) and the sample deployed (`azd deploy --all`); `invoice-worker` scaled to zero (`kubectl -n invoices get pods` shows none).

## Steps

| # | Do | Show | Say |
|---|---|---|---|
| 1 | From the laptop: `az network public-ip list -g <resource group> -o table`; `az aks show … --query apiServerAccessProfile` | Two public IPs attached to nothing; a private cluster | Nothing takes traffic from the internet; operators come in through Bastion, opened for this session only |
| 2 | On the jumpbox: `kubectl get deploy -A -l functions-console/app` | Three Function apps in three namespaces, `invoice-worker` at 0/0 | A Function app is a Deployment with one label: that is all the console needs |
| 3 | `infra/scripts/send-sample-traffic.sh 10` | Ten orders accepted, each with an id and a total | `orders-api` queues an invoice request for each order, with its own workload identity: no key anywhere |
| 4 | `kubectl -n invoices get pods -w` | `invoice-worker` instances appear within about 25 seconds | KEDA reads the queue with the app's identity and scales it from zero |
| 5 | `kubectl -n invoices logs deploy/invoice-worker` | One "Invoice INV-…" line per order | The work is done; next, the same views without `kubectl` |
| 6 | `http://localhost:8400`, sign in | The three apps with their statuses; open `invoice-worker`: instances, KEDA scaling, settings with secrets masked | The same views as Kudu, without `kubectl`; the console reads everything with your own token, so it shows only what your roles allow |

## If something fails

- **The page stops answering:** the session may have ended (the reaper removes Bastion at its time): `infra/scripts/bastion-up.sh 2`, then `keep-console-open.sh` again.
- **The log page of `invoice-worker` says no instance is running:** it is scaled to zero; step 3's orders start instances, and the page switches to streaming by itself.
- **The session ended:** `infra/scripts/bastion-up.sh 2` starts a new one, or `infra/scripts/bastion-extend.sh 1` moves the end of the current one.
- **No instance appears in step 4:** check the ScaledObject with `kubectl -n invoices describe scaledobject invoice-worker` (its `Ready` condition and events).
