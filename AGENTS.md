# AGENTS.md — Functions on AKS console: Kudu-style tools for Azure Functions hosted on Kubernetes

This repository is a **public sample**: it shows one pattern, working, for anyone to read, deploy and reuse. Read [README.md](README.md) first.

## How the sample is kept

- **The README is the product:** keep its order (header, overview image, why, what it shows, how it works, what runs where, quick start, daily use, design notes, tech stack, documentation, versions and preview notes, clean up, cost, licence) and keep it true: it states only what [the verification table](docs/verification.md) shows, or says "expected" and why.
- **Decisions:** every design choice a reader could question gets a numbered line in [docs/DECISIONS.md](docs/DECISIONS.md) (date, decision, why). A decision that changes is superseded by a new line, not rewritten.
- **Verification:** every claim is checked and recorded in [docs/verification.md](docs/verification.md) (what, how, result with its date and the versions involved), including the measured cost.
- **The overview image** (`docs/overview.svg`): arrows go from the caller to what it calls; it shows SKUs and measured behaviour, not prices. Render it and look at it before publishing.
- **Demo:** [docs/DEMO-RUNBOOK.md](docs/DEMO-RUNBOOK.md) is the step-by-step script for showing the sample, written for someone else to run.
- **Ask before deciding** when a choice changes what the sample shows; propose a default.
- **Report as you go:** end every turn that did work with four lines: *done* (finished and verified), *running* (background work, with its time limit), *next* (with an estimate) and *needs you* (a decision, a sign-in, a page that could not be read) or nothing. Give every background command and helper a time limit; when one runs over, stop it and say so.
- **Grounded claims:** link the source of every product fact (feature, region, limit, version); mark what was not checked as an assumption.

## Requirements, decisions and specs

Spec-driven, milestone by milestone:

- **Business need and behaviour:** [docs/prd/](docs/prd/README.md). [PRD-000](docs/prd/PRD-000-product-overview.md) is the product overview (it plays the role of the business requirements document); per milestone, a plan and a capabilities file with stable identifiers (`P001-C03`, `P001-C03-US1`). Business language only; never renumber.
- **Hard-to-reverse decisions:** [docs/adr/](docs/adr/README.md), each with its one-line entry in [docs/DECISIONS.md](docs/DECISIONS.md); reversible choices are one-line entries only. A design that would contradict an ADR proposes a new ADR.
- **Changes:** OpenSpec (`openspec/`, `/opsx-propose`, `/opsx-apply`, `/opsx-archive`). Proposals cite capability identifiers; tasks name their check and are tagged `[cloud agent]` (offline) or `[Azure]` (needs the environment). After archiving, fill in each new spec's Purpose and run `openspec validate --all --strict`.
- **Cloud agent:** do only `[cloud agent]` tasks, in order: implement, run the named check, tick, commit on the PR branch; never tick `[Azure]` tasks; no `azd` or `az`; say in the PR when something cannot be verified offline.

## Rules

- **This repository is public.** Never commit secrets, keys, tokens, tenant or subscription IDs, e-mail addresses or real user data; tenant-specific values (tags, IDs) go to the azd environment, never to files. Use your own Entra identity and managed identities; local settings go to `.env` (git-ignored).
- **Neutral wording:** describe products factually, with dates and versions; no verdicts, no "production-ready", no claims the repository does not show.
- **Fictional scenario and data** only; screenshots taken in one session and cleaned of identities.
- **Commits:** conventional commits (`feat: …`, `fix(infra): …`, `docs: …`), ending with the trailer `Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>`.
- **CI** (`.github/workflows/ci.yml`) stays green on every pull request; each job can be run locally with the commands it shows.

## Infrastructure

- **One Terraform root** (`infra/`, one state), one file per part of the architecture. The files from shared building blocks (`key-vault.tf`, `monitoring.tf`, `main.tf`, `providers.tf`, …), the modules in `infra/modules/` and the hook steps in `infra/hooks/<event>/` stay as they are, so that their improvements can be merged in later. Put the sample's own resources in a new file of `infra/` (calling a module of `infra/modules/` where one fits), its settings as variables mapped in `infra/main.tfvars.json`, its outputs as azd values, and its steps in `infra/hooks/<event>/NN-<name>.sh`.
- **Before every `azd provision`:** `azd provision --preview` (one plan for the whole root) and read it: only expected adds and changes, no unexpected destroy. Module tests: `terraform init -backend=false && terraform test` in `infra/modules/<module>`.

## Code humans can maintain

Everything here must be maintainable by human developers, whoever (or whatever) wrote it. A developer new to the project understands a module in minutes and changes it with confidence.

- **Simple and explicit over clever:** no metaprogramming, hidden magic or generic frameworks; an abstraction only when a second real use exists.
- **One role per unit:** a module states its role in one or two lines at the top; a function does one thing and fits on a screen (about 40 lines), otherwise split it into named steps.
- **Names carry meaning:** domain words, full words, booleans that read as questions; no single letters except short loop indices.
- **Flat control flow:** early returns, named intermediate values, no dense one-liners or formatter opt-outs.
- **Comments explain why** (the decision, the constraint, a link to the design or ADR), never what the code already says.
- **Consistency beats preference:** follow the patterns already in the repository before introducing a new one.
- **Few dependencies:** ask before adding one; prefer the standard library and what is already used.
- **Tests read as documentation:** named after the behaviour or spec scenario they check; arrange, act, assert.
- **Read your diff as a reviewer before calling a change done;** if a piece cannot be explained simply, rewrite it.

## Known pitfalls

If `.fast-start/pitfalls.md` exists (local only, git-ignored: never commit, copy or quote it), read it before changing
infrastructure or services: it lists pitfalls known for this kind of project.

- An Azure custom role rejects `managedClusters/keda.sh/scaledobjects/read` (`InvalidDataActionOrNotDataAction`): use `managedClusters/customresources/read` (narrow with an ABAC condition on the assignment, preview).
- AKS refuses a VM size that the quota list shows (`The VM size of … is not allowed in your subscription`): pick one from the allowed list in the error and set `AKS_NODE_VM_SIZE`.
- `kubectl cp` fails in images without `tar`: pass a script as `python3 -c "$(cat file)"` and data through stdin.
- `azd provision --preview` stops with "No container runtime (Docker/Podman) is installed" when services build locally (`remoteBuild: false`): run it where Docker works (the jumpbox), or put a `docker` shim that forwards to Podman first on PATH for the laptop.
- `az rest` on Graph authentication methods (Temporary Access Pass, its policy) returns 403: the Azure CLI's token lacks those scopes; use Microsoft Graph PowerShell (`Connect-MgGraph -Scopes UserAuthenticationMethod.ReadWrite.All`), and request no scope you don't use.
- `Connect-MgGraph -UseDeviceCode` gives up after 120 seconds: start it only when the person is ready to type the code, and print the code unbuffered (no `| grep`).
- `kubectl auth can-i --as <oid> --as-user-extra oid=<oid>` is refused under Azure RBAC, even to a cluster admin: check a user's rights by signing in as that user (test users with Temporary Access Passes).
- `azd deploy` (kubectl apply) leaves environment variables added with `kubectl set env`: remove them with `kubectl set env deploy/<name> NAME-` after a manual check.
- Creating a Temporary Access Pass returns 403 `accessDenied` although the Graph sign-in worked: the Authentication Administrator role (PIM) has expired; activate it, then sign in to Graph again.
- `kubectl port-forward` to a Service pins one pod: load sent through it fails when a restart replaces that pod; send load from a pod in the cluster (`send-orders-steadily.sh`).
- An exec in a pod fails with `exec …: invalid argument`: an argument holds a NUL character; pass escapes (`\0`) for the command to expand instead.
- The console answers 503 during a long command: a blocking call in an `async` FastAPI handler stops the event loop and the health probe; run it with `run_in_threadpool`.
- An optional azd value renders as `<no value>` in a `*.tmpl.yaml` manifest when unset (`{{ .Env.NAME }}`, Go templates): write ``{{ index .Env `NAME` }}``, which renders an empty string.
- Apps go Pending (`Insufficient cpu`) after a provision adds an AKS add-on (Container Insights): the system pool's CPU is already requested by add-ons; raise `AKS_NODE_COUNT` (D47) and read the preview for new agents.
- `localhost:8400` is unreachable after a new Bastion session although `keep-console-open.sh` runs: a copy from an earlier session still holds port 2222 with a tunnel to the deleted host; stop every old `keep-console-open.sh` and `az network bastion tunnel` process first (`ss -ltnp | grep 2222`).
- A push to a pull request starts no CI run at all (not even `action_required`): the PR conflicts with `main`, and `pull_request` workflows wait for a mergeable PR; merge `main` into the branch (`gh pr view <n> --json mergeable`).
- `azd down` stops with `403` deleting the console's OAuth2 permission grant (admin consent) when signed in with the Azure CLI: the other resources are gone; delete the app registration with `az ad app delete --id <appId>`, which removes its service principal and the grant.
Add a pitfall here every time something bites you, in one line: the symptom, then what to do.
