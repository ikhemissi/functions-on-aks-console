# Design

## Context

The console acts only as the signed-in user ([ADR-0002](../../../docs/adr/ADR-0002-act-as-the-signed-in-user.md)), reads only the Kubernetes API ([ADR-0003](../../../docs/adr/ADR-0003-kubernetes-api-is-the-source-of-truth.md)) and runs privately ([ADR-0005](../../../docs/adr/ADR-0005-private-only.md)). The only Kubernetes API that reaches a container's files, environment and processes is `pods/exec`, so all three capabilities run commands in the instance as the user; this is why shells get their own role ([ADR-0007](../../../docs/adr/ADR-0007-debugger-role-for-exec.md)). Choices made with the owner on 2026-12-16: a debugger role, command-at-a-time console, browse and download only with a 100 MB limit, the actual environment with Secret values masked, a 10-minute idle limit and a 30-second limit per command.

Observed on the cluster (2026-12-16, `orders-api`, Functions base image `4-python3.13`): `bash`, `ps`, `top`, `tar`, `base64`, `stat`, `find` and `python3` are present; the container runs as root (uid 0); `/home/site/wwwroot` holds `function_app.py`, `host.json`, `orders.py`, `requirements.txt`.

## Goals / Non-Goals

**Goals:** every acceptance criterion of [PRD-003 capabilities](../../../docs/prd/PRD-003-debug-capabilities.md), checked on the private cluster with a debugger, a reader and the audit log.

**Non-Goals:** an interactive terminal (`top`, `vi`); uploading or editing files; attaching a debugger, memory dumps, profiling; containers other than the app's first one.

## Decisions

| # | Decision | Alternatives | Why |
|---|---|---|---|
| D1 | Each command is one `exec` of `["/bin/sh", "-c", "cd <cwd> && <command>"]` in the app's first container, through the Kubernetes client's `stream` with the user's token; stdout and stderr shown apart, then the exit code | An interactive session kept open (xterm.js) | Owner's choice: Kudu CMD style, no frontend library, each command audited; `stream` and `websocket-client` already come with the `kubernetes` package |
| D2 | The console keeps the working directory per user, instance and console; `cd <dir>` runs `cd <cwd> && cd <dir> && pwd` and stores the answer | Let the user prefix every command | What Kudu's CMD console does |
| D3 | Limits: 30 s per command (the exec is closed and the page says so), output cut at 1 MB, console closed after 10 minutes without a command | No limits | Owner's choice (30 s, 10 min); 1 MB keeps a page usable |
| D4 | Files: list with `["find", <dir>, "-mindepth", "1", "-maxdepth", "1", "-printf", "%y\t%s\t%T@\t%f\n"]`, download with `["stat", "-c", "%F %s", <path>]` then `["base64", "-w", "0", <path>]`, decoded in memory and sent whole (at most 100 MB, D41); refused above 100 MB | `kubectl cp` (tar) | Arguments, never a shell (no injection through names); the image has GNU `find`, `stat`, `base64` (observed) |
| D5 | Environment: `["cat", "/proc/1/environ"]`, split on NUL; each name attributed to its declared source (`env`, a readable ConfigMap, a Secret) | The declared settings only (M1 view) | Owner's choice: runtime variables matter for debugging |
| D6 | Masking: values from `secretKeyRef` and from an `envFrom` Secret are masked; when an `envFrom` Secret exists, every name not attributable to `env`, a readable ConfigMap or Kubernetes (`KUBERNETES_*`, `*_SERVICE_*`, `*_PORT*`, `HOSTNAME`) is masked with a note | Read the Secret's keys | The console has no right to read Secrets (ADR-0002); masking protects screen shares — a debugger can read any variable with a command, which is why the role is separate (ADR-0007) |
| D7 | Processes: `["ps", "-eo", "pid,pcpu,rss,args", "--no-headers"]` every 5 s while the page is open (one exec per refresh), memory shown in MB | The metrics API | Metrics are per container, not per process |
| D8 | Whether the console, files and environment are open to the user: a SelfSubjectAccessReview for `create` on `pods/exec` in the namespace (as M2's D3); a refused review falls back to trying, and a 403 on the exec is shown with the needed role | Try first | The reader sees why before trying (P003-C01-AC2) |
| D9 | Commands are POSTs with the M2 change token and the Origin check; the instance must belong to the app (its labels match the Deployment's selector) | A WebSocket per console | Same protection as M2's changes; one request per command keeps the audit and the code simple |

## Risks / Trade-offs

- **Azure RBAC data action for exec** [Inference]: `Microsoft.ContainerService/managedClusters/pods/exec/action` is expected to allow `create pods/exec`; checked in task 5.2 with the test user.
- **Exec through the private API server from the console pod** [Inference]: the client's WebSocket upgrade with the user's bearer token is expected to work as other calls do; checked in task 5.3.
- **Commands in the audit log** [Inference]: the exec request's URI carries the command (`?command=…`), so `AKSAudit` at `kube-audit` is expected to show it; checked in task 5.4.
- **The container runs as root:** a debugger can change anything in the instance until it restarts; the role is separate and assigned per namespace (ADR-0007).
- **Exec load:** one exec per command and per 5-second refresh; negligible against the idle audit volume (V15).

## Measurements

Measured 2026-12-16/17 (V25–V27): `ls /home/site/wwwroot` answered at once (owner, under the 2 s target); the three [Inference] risks above hold (exec allowed by `pods/exec/action`, exec through the private API server with the user's token, the full command in `AKSAudit`'s request URI). Download time for a 10 MB file was not measured. Two defects found on the cluster and fixed: a blocked event loop during long commands (D43) and a NUL character in exec arguments.
