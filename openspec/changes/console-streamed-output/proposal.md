# Proposal

## Why

The instance console (P003-C01, [PRD-003](../../../docs/prd/PRD-003-debug.md)) shows a command's output only when it ends, and stops every command at 30 seconds by closing the connection to the cluster. That makes `tail -f`, `ping` or a slow script unusable for debugging, and a stopped command probably keeps running in the instance. The owner chose the middle option over an interactive terminal (2026-12-19): stream the output and allow Ctrl+C, keeping one command per call so each one stays in the audit log under the person's name (D38, ADR-0002, ADR-0007).

## What Changes

- The console streams a command's output to the page as it comes, line after line, over a WebSocket of the console's own page; the exit code ends the entry, as today.
- A **Stop** button and Ctrl+C in the prompt interrupt the running command: the console sends SIGINT to the command's process group as its own `exec`, then SIGKILL if it has not ended 2 seconds later. Each stop is in the audit log under the user, like the command.
- The limit per command goes from 30 seconds to 5 minutes (owner's choice, 2026-12-19); at the limit the console stops the command the same way, so that it does not keep running in the instance. The 1 MB output cap and the 10-minute idle close stay.
- A silent command keeps its connection: the console sends a heartbeat so that the ingress does not close an idle WebSocket.
- Without JavaScript, the form posts the command and the page shows its output at the end, as today.
- **BREAKING** for the 30-second limit stated in the spec, the README and the runbook (`sleep 60` no longer stops at 30 s).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `instance-shell`: commands stream their output and can be stopped (new P003-C01-AC5); the limit per command becomes 5 minutes and a stopped command ends in the instance (P003-C01-AC3); stops are audited like commands (P003-C01-AC4).

## Impact

- **Code:** `services/console/console/instances.py` (exec that yields output as it comes and reports the process group), `shell.py` (the command script with its own process group, the stop command, the new limit), a new `console_socket.py` (the WebSocket, same checks as `log_socket.py`: signed-in user, Origin of a console page, the user's token), `debug_routes.py`, `templates/console.html`, `static/instance.js` (streaming, Stop, Ctrl+C), `static/instance.css`.
- **Tests:** `services/console/tests/test_debug.py` and the fake API server's exec.
- **Docs:** PRD-003 capabilities (AC3 changed, AC5 added), `docs/DECISIONS.md` (D39 superseded, new D-lines), `docs/verification.md`, README, runbook step 12.
- **Infrastructure:** none; no new role (stops are `pods/exec`, which the debugger role holds, ADR-0007). No new dependency.
