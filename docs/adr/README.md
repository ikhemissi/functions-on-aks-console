# Architecture decision records

An ADR records a decision that is **hard to reverse**: changing it later means rewriting several services, migrating data, re-issuing credentials, redeploying infrastructure or breaking a contract. Everything else (libraries, tunables, naming, SKUs) goes to [the decisions](../DECISIONS.md) as a one-line entry, or to the design of the OpenSpec change. Every ADR also has its one-line entry there, linking to it.

## Rules

- One file per decision: `ADR-NNNN-<slug>.md`, from [TEMPLATE.md](TEMPLATE.md), listed below.
- **Why hard to reverse** is mandatory: if it cannot be written, the choice is not an ADR.
- An accepted ADR is not edited: write a new one that supersedes it and update both statuses.
- When a design would contradict an ADR, propose a new ADR instead of diverging silently.

## Index

| ADR | Decision | Status |
|---|---|---|
| [ADR-0001](ADR-0001-web-console-in-the-cluster.md) | The console is a web app running in the cluster it manages | accepted, access amended by ADR-0005 |
| [ADR-0002](ADR-0002-act-as-the-signed-in-user.md) | The console acts on the cluster as the signed-in user | accepted |
| [ADR-0003](ADR-0003-kubernetes-api-is-the-source-of-truth.md) | The Kubernetes API is the console's only source of truth; no database | accepted |
| [ADR-0004](ADR-0004-python-fastapi-backend.md) | The console's backend is Python with FastAPI | accepted |
| [ADR-0005](ADR-0005-private-only.md) | Private only: no public endpoint; operators reach the network through Bastion and a jumpbox | accepted |
| [ADR-0006](ADR-0006-console-owned-settings.md) | Settings edited in the console live in a ConfigMap the console owns | accepted |
| [ADR-0007](ADR-0007-debugger-role-for-exec.md) | Shells, files and processes go through exec, granted by a separate debugger role | accepted |
