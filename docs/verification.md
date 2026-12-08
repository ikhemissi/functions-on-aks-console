# Verification

What was checked, how and when. The README states only what this page shows, or says "expected" and why.

| # | Check | How | Result |
|---|---|---|---|
| V1 | TODO: what must be true | TODO: the command, query or steps | pending |
| V2 | The cost of an idle day, and of a day of use | Cost Management, by meter and day | pending |
| V3 | Built-in AKS RBAC roles do not cover the console's reads: Reader has no Secrets and no KEDA `ScaledObject`; Writer has Secrets but no KEDA; Admin has all | `az role definition list --name "Azure Kubernetes Service RBAC Reader"` (and Writer, Admin), `--query "[0].permissions[0].dataActions"` | confirmed, 2026-12-08, Azure CLI, built-in role definitions of that date |
| V4 | The console can exchange a signed-in user's token for one accepted by the AKS API server (on-behalf-of) | Sign in to the deployed console, list pods; check the audit log shows the user ([ADR-0002](adr/ADR-0002-act-as-the-signed-in-user.md)) | pending (M1) |
