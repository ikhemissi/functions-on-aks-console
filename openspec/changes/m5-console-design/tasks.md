# Tasks

## 1. Foundation (P005-C01)

- [x] 1.1 [cloud agent] `static/console.css` (tokens light and dark, components), `static/icons.svg` (Material Symbols subset, Apache 2.0 notice in `services/console/THIRD-PARTY-NOTICES.md`), mount `/static` in `main.py`; `base.html` with the app bar and breadcrumbs block; verify a test that every page's assets are local paths, and the existing tests
- [x] 1.2 [cloud agent] App list: summary cards, status chips, failing first; verify tests for the summary counts and the order
- [x] 1.3 [cloud agent] App page: header (status, image tag, primary actions), tabs (Overview, Instances, Logs, Settings, History), cards; verify tests for the tabs and the header

## 2. Actions and feedback (P005-C02)

- [x] 2.1 [cloud agent] `static/console.js`: dialogs for restart, scaling and settings (D4), snackbars from `done` (D7); verify the forms still post with the change token (existing tests) and a test that each change form has its dialog text
- [x] 2.2 [cloud agent] Role banner per section, disabled controls with tooltips keeping the existing texts; verify the existing permission tests and a banner test
- [x] 2.3 [cloud agent] Key/value settings editor posting the current `NAME=value` format; verify the settings tests and one for the editor's rows

## 3. Working in an instance (P005-C03)

- [x] 3.1 [cloud agent] Instance menu per row; instance pages (console, files, environment, processes) in the new look; verify the existing M3 tests
- [x] 3.2 [cloud agent] Terminal-like console with ↑/↓ history (client-side, this console's commands); verify a test of the transcript markup
- [x] 3.3 [cloud agent] Log toolbar: filter by instance, search, pause, wrap; verify the log tests
- [x] 3.4 [cloud agent] Relative times with UTC tooltips; `GET …/instances` fragment refreshed every 10 s (D6); verify a test of the fragment and its access check

## 4. On the cluster

- [ ] 4.1 [Azure] (V31: findings fixed, contrast computed; owner pass on bfa857c open) Deploy the console; the owner walks through every page in light and dark, at 1280 and 900 pixels; contrast measured; record in verification
- [x] 4.1a Owner's walkthrough findings (2026-12-19, D49): logo instead of the grid icon, user name and refresh in the app bar, no redundant title on the app list, two tabs with Logs and History in the header; verify `pytest services/console`
- [x] 4.1b Each app's functions and triggers (P005-C01-AC6, D51): `functions-console/functions` annotation on the Deployment, KEDA as fallback; Trigger column in the app list, Functions card on Overview; the three sample apps declare theirs; verify `pytest services/console`
- [ ] 4.2 [Azure] README screenshots (one session, identities cleaned) and runbook wording; archive the change
