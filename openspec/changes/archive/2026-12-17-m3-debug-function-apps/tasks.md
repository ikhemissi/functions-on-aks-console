# Tasks

## 1. Roles and exec (P003-C01, ADR-0007)

- [x] 1.1 [cloud agent] `infra/roles.tf`: a *Functions console debugger* role (the reader's data actions plus `pods/exec/action`), `pods/exec/action` removed from the operator role and its description, output `CONSOLE_DEBUGGER_ROLE_ID`; verify `terraform fmt -check` and `terraform init -backend=false && terraform validate` in `infra/`
- [x] 1.2 [cloud agent] `infra/scripts/create-test-users.sh`: the debugger role on `invoices` for the reader test user (D32 reused); verify `shellcheck -x`
- [x] 1.3 [cloud agent] One function that runs an argument list in an instance's first container as the user (Kubernetes client `stream`, 30 s limit, 1 MB output cap, stdout, stderr and exit code apart), and a fake of it for tests; verify unit tests for the limit, the cap and the exit code
- [x] 1.4 [cloud agent] Access review for `create pods/exec` (design D8), the instance checked against the app's selector (D9); verify tests: debugger allowed, reader refused with the role named, review refused falls back to trying, an instance of another app refused

## 2. Command console (P003-C01)

- [x] 2.1 [cloud agent] Console page per instance: command form (change token, Origin), output, exit code, working directory kept per console (D1, D2), link from the instances table; verify tests for each scenario of `instance-shell` except the audit one
- [x] 2.2 [cloud agent] Idle limit: a console unused for 10 minutes is closed and the page says so (D3); verify a test with a controllable clock

## 3. Files (P003-C02)

- [x] 3.1 [cloud agent] Files page: directory listing from `find -printf` (D4), directories first, parent link; verify tests for the listing and for a name with shell characters
- [x] 3.2 [cloud agent] Download: `stat` then `base64`, decoded in memory (at most 100 MB, D41), refused above 100 MB or for non-regular files; verify a byte-exact test and the refusal test

## 4. Environment and processes (P003-C03)

- [x] 4.1 [cloud agent] Environment page from `/proc/1/environ`, sources attributed and values masked as design D6; verify tests for `secretKeyRef`, a whole Secret in `envFrom`, Kubernetes variables and a readable ConfigMap
- [x] 4.2 [cloud agent] Processes page from `ps` (D7), refreshed every 5 seconds while open; verify a test of the parsing and of the refresh endpoint

## 5. On the cluster

- [x] 5.1 [Azure] `azd provision --preview` (only the role changes and the output), `azd provision`; deploy the console from the jumpbox; run `create-test-users.sh` (debugger on `invoices`); verify the role assignments with `az role assignment list`
- [x] 5.2 [Azure] As the test user: console open on an `invoice-worker` instance, refused on `orders-api` with the role named; record whether `pods/exec/action` covers `create pods/exec` and whether Azure RBAC answers the review (P003-C01-AC2)
- [x] 5.3 [Azure] As the owner: `ls /home/site/wwwroot` in `orders-api`, time to output under 2 s; `sleep 60` stopped at 30 s; idle close after 10 minutes (P003-C01-AC1, AC3); record the times
- [x] 5.4 [Azure] `AKSAudit` shows each command under the user's name with the command (P003-C01-AC4)
- [x] 5.5 [Azure] Download `host.json` and compare its SHA-256 with the instance's; environment with masking; processes refreshing (P003-C02-AC1, P003-C03-AC1, AC2)
- [x] 5.6 [Azure] Walkthrough of the PRD-003 demo with the owner; README (capabilities, roles, daily use), runbook (M3 steps), verification
