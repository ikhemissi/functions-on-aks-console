# Proposal

## Why

The console's pages are plain HTML tables and forms stacked on one long page, with browser popups for confirmations; the owner finds them neither modern nor ergonomic. Milestone 5 ([PRD-005](../../../docs/prd/PRD-005-design.md)) gives every page the Material 3-inspired look the owner approved on 2026-12-18 and makes the common tasks quicker, without changing what the console can do or how it reaches the cluster.

## What Changes

- One stylesheet of design tokens (colour roles, shape, elevation, type scale), light and dark, primary Azure blue; vendored Material Symbols as inline SVG; no framework, no build, no request to the internet (D48).
- App list: summary cards and status chips, failing first. App page: top app bar, breadcrumbs, header with status and primary actions, tabs (Overview, Instances, Logs, Settings, History).
- Dialogs instead of `confirm()`, snackbars for results, one role banner per section with disabled buttons and tooltips.
- Instance actions in a menu per row; a terminal-like console (Enter to run, ↑ for history); a log toolbar (filter by instance, search, pause, wrap); a key/value settings editor; relative times with exact UTC on hover; the instances table refreshed every 10 seconds.

## Capabilities

### New Capabilities

- `console-design`: the shared look and layout of every page (P005-C01).
- `console-interaction`: dialogs, snackbars, role banners, settings editor, instance menu, terminal-like console, log toolbar, relative times (P005-C02, P005-C03).

### Modified Capabilities

None: the existing specs keep their behaviour; texts they check (for example "Your role on this namespace does not allow changes") stay.

## Impact

- `services/console/console/templates/` (all pages), a new `services/console/console/static/` (CSS, icons, small scripts) served by FastAPI's static files; `main.py` mounts it.
- Tests: page structure (tabs, dialogs, banner), every page links only local assets, the existing behaviour tests still pass.
- Licence notice for the vendored Material Symbols (Apache 2.0); README screenshots and demo runbook wording.
