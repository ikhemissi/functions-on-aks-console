# Proposal

## Why

Milestones 1 and 2 let developers see and manage their Function apps on AKS; to look inside a running instance (files, environment, processes) they still need `kubectl exec`. Milestone 3 ([PRD-003](../../../docs/prd/PRD-003-debug.md)) adds Kudu's debug console, file browser, environment page and process explorer, from the browser, as the signed-in user.

## What Changes

- A command console per instance, Kudu CMD style: one command at a time, run as the user through Kubernetes `exec`, each command its own audited call, with a working directory kept by the console, a 30-second limit per command and a 10-minute idle limit (P003-C01).
- A file browser per instance: list a directory (name, size, date) and download a file up to 100 MB; no upload or edit (P003-C02).
- An environment page with the instance's actual process environment, values that may come from Secrets masked, and a process list (id, command, CPU, memory) refreshed every 5 seconds (P003-C03).
- **BREAKING:** a third role, *Functions console debugger*, holds `pods/exec`; the operator role no longer does ([ADR-0007](../../../docs/adr/ADR-0007-debugger-role-for-exec.md), superseding that part of [ADR-0002](../../../docs/adr/ADR-0002-act-as-the-signed-in-user.md)). Someone who has the operator role and needs shells gets both roles.
- The test user gets the debugger role on `invoices`; on `orders` they stay a reader, so the shell is refused there with the reason.

## Capabilities

### New Capabilities

- `instance-shell`: commands in a running instance from the browser, limits, refusal for users without the debugger role, audit (P003-C01).
- `instance-files`: browse and download an instance's files (P003-C02).
- `instance-runtime`: an instance's actual environment, Secret values masked, and its processes (P003-C03).

### Modified Capabilities

None at spec level: `app-lifecycle` and `settings-edit` keep their requirements; only the operator role's definition changes (infrastructure, ADR-0007).

## Impact

- `services/console/`: exec as the user with the Kubernetes client's stream support (already a dependency through `websocket-client`), new pages and routes per instance, access reviews for `pods/exec`, tests against the fake API server with a fake exec.
- `infra/roles.tf`: the debugger role; `pods/exec/action` removed from the operator role; its output `CONSOLE_DEBUGGER_ROLE_ID`.
- `infra/scripts/create-test-users.sh`: the debugger role on `invoices` for the reader test user.
- `docs/adr/ADR-0007`, ADR-0002 status note, `docs/prd/PRD-003-*` (decisions folded in), README, runbook, verification.
