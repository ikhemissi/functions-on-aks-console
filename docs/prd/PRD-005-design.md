# PRD-005 — Design: a modern, ergonomic console

**Status:** delivered (2026-12-19) · **Capabilities:** [PRD-005-design-capabilities.md](PRD-005-design-capabilities.md)

## Goal

The console works as before, but looks and feels like a current web app: Material 3-inspired, with the failing app and the next action visible at a glance, fewer clicks to the tools of an instance, and no browser popups. The preview the owner approved on 2026-12-18 sets the look (D48).

## Users

| User | What they need from this milestone |
|---|---|
| App developer | Find the failing app, its instances and its logs quickly; read the page on a laptop screen, light or dark |
| On-call engineer | Restart or change settings with a clear confirmation of what will happen, and see the result |
| Platform operator | People understand what their role lets them do without trying |

## Prerequisites

M4 delivered; the preview of 2026-12-18 approved (D48).

## Delivery plan

| # | Capability | Change | Status |
|---|---|---|---|
| 1 | P005-C01 — Look and layout | `m5-console-design` | delivered |
| 2 | P005-C02 — Actions and feedback | `m5-console-design` | delivered |
| 3 | P005-C03 — Working in an instance | `m5-console-design` | delivered |

## Demo

Open the console in dark mode: the summary shows one failing app first; open `orders-api`, go through its tabs, restart it from the header through the dialog, see the snackbar; open an instance's console from its menu, run two commands with ↑ to recall the first; filter the logs by instance and pause them; edit a setting in the key/value editor.

## Out of scope

A JavaScript framework or build step; new features beyond M1–M4's; localisation.
