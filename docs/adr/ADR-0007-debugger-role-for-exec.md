# ADR-0007 — Shells, files and processes go through exec, granted by a separate debugger role

**Status:** accepted · **Date:** 2026-12-16 · **Supersedes:** the `pods/exec` part of the operator role in [ADR-0002](ADR-0002-act-as-the-signed-in-user.md)

## Context

Milestone 3 ([PRD-003](../prd/PRD-003-debug.md)) adds Kudu's debug console, file browser, environment page and process explorer. The Kubernetes API reaches a container's files, environment and processes only through `pods/exec`: whoever can list files can also run any command. In the sample, as with the Azure Functions base images, the container runs as root (observed 2026-12-16, uid 0), so a command can read every variable and mounted file, Secret values included, and change the instance until it restarts. ADR-0002 gave `pods/exec` to the operator role, whose other rights (restart, scale, settings) carry far less risk.

## Decision

- **A third custom role, *Functions console debugger*:** the reader's data actions plus `Microsoft.ContainerService/managedClusters/pods/exec/action`, assignable per namespace like the others.
- **The operator role loses `pods/exec/action`.** Someone who both changes and debugs an app gets both roles.
- **Every console, file and process view runs as the user through `exec`,** one call per command or view, so that Azure RBAC decides and the cluster's audit log records each one under the person (ADR-0002).

## Why hard to reverse

Role definitions become part of how companies grant access: assignments are made against the debugger role, and moving exec back into the operator role later would silently widen every operator's rights.

## Consequences

- Platform teams can give developers restarts and settings without shells, and shells only where and when needed (for example a time-bound assignment).
- The environment page masks values that may come from Secrets for screen shares, but a debugger can read them with a command; the role is what protects them.
- One more role to assign; the test user gets the debugger role on `invoices` only.

## Alternatives

| Option | Why not |
|---|---|
| Keep exec in the operator role (ADR-0002 as written) | Everyone who may restart an app could read its Secrets and change its files |
| An ephemeral debug container (`kubectl debug`) | Needs `pods/ephemeralcontainers` rights and an image to pull into a private cluster; does not see the app's processes without a shared process namespace |
| A sidecar agent in each app serving files and processes | Changes every app's manifest and gives the agent standing rights; the audit would show the agent, not the person |
