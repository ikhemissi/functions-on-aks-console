# Design

## Context

The console is a FastAPI service rendering Jinja2 templates with a little inline CSS and JavaScript (`templates/base.html`), no build step (M2 design D5), in a private cluster (ADR-0005). The owner approved a preview on 2026-12-18 (D48): Material 3-inspired tokens, Azure blue, light and dark, the app list with a summary and status chips, the app page with a header, tabs, a role banner, cards, an instance menu, a restart dialog and a snackbar. The preview's files, in `preview/` next to this design (`tokens.css` and four HTML mockups, open them over a local HTTP server), are the starting point. No behaviour changes: every existing test keeps passing.

## Goals / Non-Goals

**Goals:** the acceptance criteria of [PRD-005 capabilities](../../../docs/prd/PRD-005-design-capabilities.md); pages that still work without JavaScript for reading and posting changes.

**Non-Goals:** a JavaScript framework, a build step, new console features, localisation.

## Decisions

| # | Decision | Alternatives | Why |
|---|---|---|---|
| D1 | `static/console.css` holds the tokens (CSS custom properties) and components (app bar, cards, chips, buttons, tabs, banner, menu, dialog, snackbar, table, terminal); dark through `prefers-color-scheme` | Material Web, Fluent UI web components | D48: no bundling, served from the console |
| D2 | Icons: the few Material Symbols needed, as an SVG sprite in `static/icons.svg`, used with `<svg><use href>`; licence notice for Apache 2.0 | Icon font from a CDN | Nothing from the internet; one small file |
| D3 | `static/console.js`, one module of small named functions: tabs (hash-based, so a tab has a URL), dialogs (`<dialog>` element), menus, snackbars, relative times, the instances refresh, console history, log toolbar | Inline scripts per page | One place to read; each function is one behaviour |
| D4 | Progressive enhancement: forms keep posting with the change token; the script only intercepts the submit to show the dialog first | Fetch-based changes | Keeps M2's guard (change token, Origin) and the tests unchanged |
| D5 | Tabs are sections of the same page (no new routes); the logs tab links to the log page, which gets the toolbar | Separate pages | No new server code; the log WebSocket stays on its page |
| D5a | Superseded D5 after the owner's walkthrough (2026-12-19, D49): two tabs, Overview (scaling and instances) and Settings; Logs and History are links in the header; the previous logs of a restarted instance open from its restart count | Five tabs | The Logs and History tabs only linked to their pages, and the instances are what an operator looks at first |
| D6 | The instances table refreshes by fetching the app page's instances fragment every 10 seconds (a new `GET …/instances` returning the table) | WebSocket | Same pattern as the processes table (M3 D7) |
| D7 | Snackbars read the existing `done` query parameter; refusals keep their page | New message mechanism | No server change |

## Risks / Trade-offs

- **Hand-written components drift from Material 3:** the tokens follow Material 3's roles and scales; the look is "inspired", as the owner asked, not a Material implementation.
- **Accessibility:** dialogs use the native `<dialog>` (focus trap, Escape); menus and tabs get ARIA roles and keyboard support; checked with the browser's accessibility tree in tests where possible and by hand on the cluster.

## Measurements

To fill during apply: contrast ratios of the main colour pairs, light and dark; the size of the static assets.

Computed on 2026-12-18 from the token values in `static/console.css` (WCAG 2 relative luminance); to be confirmed in the browser on the cluster (task 4.1):

| Pair (text on background) | Light | Dark |
|---|---|---|
| on-surface on surface | 16.2:1 | 14.3:1 |
| on-surface-variant on surface-container | 8.2:1 | 9.6:1 |
| primary (links) on surface | 5.1:1 | 10.9:1 |
| on-primary on primary (filled button) | 5.4:1 | 7.7:1 |
| Running chip (success on success-container) | 5.1:1 | 5.9:1 |
| Failing chip (error on error-container) | 5.1:1 | 7.8:1 |
| Idle chip (on-surface-variant on neutral-container) | 7.4:1 | 7.1:1 |
| Starting chip (warning on warning-container) | 5.0:1 | 6.7:1 |

Static assets after tasks 1.1–1.3: `console.css` 8.3 kB, `icons.svg` 3.3 kB (uncompressed).
