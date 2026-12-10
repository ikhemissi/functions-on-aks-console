# Demo runbook

A step-by-step script to show the sample, written so that someone else can run it.

**Status:** draft. Steps 1 to 5 were run on 2026-12-10; the console steps follow its deployment to the private cluster (task 7.4 of `m1-see-function-apps`) and are checked in the milestone walkthrough (task 6.4).

## Before the demo (about 20 minutes)

- [ ] Environment provisioned (`azd provision`, see the README's quick start).
- [ ] Bastion session open for the demo's length plus one hour: `infra/scripts/bastion-up.sh 3` (about 11 minutes).
- [ ] Tunnel open in its own terminal: `infra/scripts/bastion-tunnel.sh`; then `ssh -F .azure/<environment>/ssh/config jumpbox` works.
- [ ] On the jumpbox, signed in (`az login`) and the sample deployed (`azd deploy --all`); `invoice-worker` scaled to zero (`kubectl -n invoices get pods` shows none).

## Steps

| # | Do | Show | Say |
|---|---|---|---|
| 1 | From the laptop: `az network public-ip list -g <resource group> -o table`; `az aks show … --query apiServerAccessProfile` | Two public IPs attached to nothing; a private cluster | Nothing takes traffic from the internet; operators come in through Bastion, opened for this session only |
| 2 | On the jumpbox: `kubectl get deploy -A -l functions-console/app` | Three Function apps in three namespaces, `invoice-worker` at 0/0 | A Function app is a Deployment with one label: that is all the console needs |
| 3 | `infra/scripts/send-sample-traffic.sh 10` | Ten orders accepted, each with an id and a total | `orders-api` queues an invoice request for each order, with its own workload identity: no key anywhere |
| 4 | `kubectl -n invoices get pods -w` | `invoice-worker` instances appear within about 25 seconds | KEDA reads the queue with the app's identity and scales it from zero |
| 5 | `kubectl -n invoices logs deploy/invoice-worker` | One "Invoice INV-…" line per order | The work is done; next, the same views without `kubectl` |
| 6 | Open the console through the tunnel and sign in | The app list, with statuses | To be written with the console's deployment |

## If something fails

- **The tunnel drops** (its SSH certificate lasts about an hour): run `infra/scripts/bastion-tunnel.sh` again.
- **The session ended:** `infra/scripts/bastion-up.sh 2` starts a new one, or `infra/scripts/bastion-extend.sh 1` moves the end of the current one.
- **No instance appears in step 4:** check the ScaledObject with `kubectl -n invoices describe scaledobject invoice-worker` (its `Ready` condition and events).
