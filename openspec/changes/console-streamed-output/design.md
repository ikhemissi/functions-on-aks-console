# Design

## Context

See proposal.md for the why. Today `run_command` (`debug_routes.py`) posts a form, runs the command as one `exec` in a worker thread (D43) with `instances.run_in_instance`, collects the output until the end or the limit (`collect_output`), stores it in the user's console state (`shell.record_result`) and redirects to the console page. At the limit it closes the exec connection; the process is not signalled, so it probably keeps running in the instance [Inference, checked in task 4.2]. The log page already streams through a WebSocket (`log_socket.py`) with the checks this change reuses: a signed-in user, the Origin of a console page (D26), a new API client with the user's current token per request (ADR-0002), blocking cluster calls in threads.

The design relies on ADR-0002 (act as the user), ADR-0004 (FastAPI), ADR-0005 (private, through the add-on's internal NGINX) and ADR-0007 (the debugger role holds `pods/exec`); it keeps D38 (one command at a time, each one `exec`, the console keeps the working directory) and supersedes D39's 30-second limit for the streaming path.

## Goals / Non-Goals

**Goals:** the scenarios of the `instance-shell` delta; no new dependency, no build step (M5 D48); the form keeps working without JavaScript.

**Non-Goals:** a TTY, interactive programs (`vi`, `top`), standard input to a running command, tab completion, several commands at once in one console.

## Decisions

| # | Decision | Alternatives | Why |
|---|---|---|---|
| D1 | A WebSocket per open console page, `…/instances/{instance}/console/socket`, in a new `console_socket.py` with `log_socket.py`'s checks; the client sends `{"command", "change_token"}` or `{"stop": true}`, the server sends `{"output": …, "stream": "stdout"\|"stderr"}`, `{"heartbeat": true}` and `{"outcome", "directory"}` | Server-sent events plus a POST for stop; long polling | One channel both ways for the output and the stop; the same pattern and checks as the log stream, already working through the ingress |
| D2 | The command runs as `setsid -w /bin/sh -c '<marker with $$> >&2; cd <dir> && <command>'`: its own session and process group, whose id the script writes first on stderr behind a control character; the console takes it out of the output | Signal only the shell's PID; `pkill -P` | A group signal reaches the command and its children (`tail`, pipelines); `setsid` is in util-linux, expected in the Functions base images [Inference, checked in task 4.1]; `pkill` (procps) may be missing |
| D3 | Stop is a second `exec` as the user: `kill -INT -<pgid>`, then, if the group is still there after 2 seconds, `kill -KILL -<pgid>`; the limit and the 1 MB cap stop the command the same way | Close the exec connection (today) | The command ends in the instance; each stop is in the audit log under the user (spec), with the debugger role's existing `pods/exec` |
| D4 | The exec is read in a worker thread that puts chunks on an `asyncio.Queue`; the socket loop forwards them, sends a heartbeat after 20 seconds without output, and handles a stop message while the command runs | Read the exec on the event loop | The Kubernetes client is blocking (D43); the heartbeat keeps the add-on's NGINX from closing a silent connection (its read timeout is 60 seconds by default [Inference]) |
| D5 | Limits: 5 minutes per streamed command (owner, 2026-12-19); the form post without JavaScript keeps 30 seconds; 1 MB of output and the 10-minute idle close unchanged | 5 minutes for the post too | A post waits for the whole command behind NGINX's read timeout; the fallback stays as verified (V26) |
| D6 | When a command ends, the socket records the entry in the user's console state like the post (`shell.record_result`), so a reload shows it and the idle clock restarts | Keep streamed entries only in the page | One history for both paths; the page's ↑/↓ history keeps working |
| D7 | The page streams into the terminal block that M5 built; while a command runs the prompt is disabled and a **Stop** button replaces **Run**; Ctrl+C in the prompt sends the stop; without a socket (no JavaScript, or it closes) the form posts as today | xterm.js | No library (D38's reason holds); the change is a few named functions in `instance.js` |

New lines for `docs/DECISIONS.md` (task 3.3): D52 streamed console over a WebSocket, stop as its own audited exec to the command's process group (D1-D4, D7); D53 5 minutes per streamed command, 30 seconds for the form post (D5), superseding D39's command limit.

## Risks / Trade-offs

- **`setsid` missing from an app's image** → the console detects it (exit code 127 from `setsid`) and runs the command without a process group, with a note that Stop reaches only the shell; checked on the three sample images (task 4.1).
- **A command holds the instance's CPU for 5 minutes** → the limit and Stop end it; the 1 MB cap protects the console's memory; one command per console.
- **The console pod restarts during a command** → the socket closes; the page says the connection ended and the command was not stopped [the instance keeps it until its own end]; rare, and the processes page shows it.
- **Audit volume** → one extra `pods/exec` entry per stop; stops are rare compared with commands.
- **Output arrives in chunks, not lines** → the page appends text as it comes; a line can arrive in two pieces, which the terminal block shows unchanged.

## Migration Plan

Deploy the console (`azd deploy console`); nothing to migrate (console state lives in the session). Rollback: deploy the previous image; the form post still works.
