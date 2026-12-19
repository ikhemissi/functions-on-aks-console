# PRD-005 — Design: capabilities

**Planned** on 2026-12-18 (OpenSpec change `m5-console-design`). Identifiers are stable: never renumber (see [README](README.md)).

## P005-C01 — Look and layout

**Outcome:** every page shares one Material 3-inspired look, light or dark, readable on a laptop screen.

- **P005-C01-US1:** As an app developer, I want the failing app and the next action to stand out so that I find them without reading every row.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | Three apps, one failing | The user opens the console | A summary (apps, running instances, failing) and the list with coloured status chips, the failing app first |
| AC2 | Any page | The system is in dark mode | The page is dark, with the same contrast (WCAG AA for text) |
| AC3 | The app page | It is opened | A top app bar, breadcrumbs, the status in the header, tabs (Overview with the instances, Settings), and in the header the primary action and the links to the logs and the history |
| AC4 | A 1280 × 800 and a 900-pixel-wide window | Any page is opened | No horizontal scrolling of the page; tables scroll on their own |
| AC5 | The private cluster | Any page is opened | No request leaves for a font, icon or script on the internet |
| AC6 | Apps whose team declares their functions, and an app that does not | The user opens the console, then an app | Each app's trigger in the list; the app's functions with their triggers on its page; for an app without them, what KEDA scales it by, or that they are not declared and how to declare them |

## P005-C02 — Actions and feedback

**Outcome:** changes are confirmed in dialogs that say what will happen, results show as snackbars, and roles are explained once.

- **P005-C02-US1:** As an on-call engineer, I want the restart dialog to say what happens so that I restart with confidence.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | An operator on `orders-api` with 2 instances | They click Restart | A dialog says the 2 instances are replaced one at a time; Cancel leaves everything as is |
| AC2 | A change made | The page reloads | A snackbar says what was done and disappears after a few seconds; an error stays until dismissed |
| AC3 | A reader on `orders` | They open `orders-api` | One banner says what their role allows; the change buttons are disabled with a tooltip |
| AC4 | The settings of an opted-in app | The operator edits them | A key/value editor with add and remove rows; deployment and secret settings shown read-only with their source |

## P005-C03 — Working in an instance

**Outcome:** an instance's tools are one click away, the console feels like a terminal, and logs can be filtered.

- **P005-C03-US1:** As an app developer, I want a terminal-like console and filterable logs so that I diagnose faster.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | The instances table | The user opens an instance's menu | Console, Files, Environment & processes |
| AC2 | The console | The user presses Enter, then ↑ | The command runs; ↑ brings back the previous command |
| AC3 | The log stream of an app with 2 instances | The user filters by one instance, searches a word, pauses | Only that instance's lines, the matches highlighted, no new lines until resumed |
| AC4 | Ages and times | Shown | Relative ("38 min ago"), the exact UTC time on hover; the instances table refreshes every 10 seconds |
