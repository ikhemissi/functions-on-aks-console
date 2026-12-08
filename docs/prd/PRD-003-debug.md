# PRD-003 — Debug: console, files, environment and processes

**Status:** draft · **Capabilities:** [PRD-003-debug-capabilities.md](PRD-003-debug-capabilities.md)

## Goal

A developer opens a shell in a running instance of their app, browses its files and sees its environment and processes, as Kudu's debug console and process explorer allow, from the browser and as themselves.

## Users

| User | What they need from this milestone |
|---|---|
| App developer | Look inside a running instance to diagnose a problem |
| Platform operator | Shell access limited to people with the operator role, and every session traceable |

## Prerequisites

M2 delivered; the operator role includes opening a shell (P001-C01 open decision).

## Delivery plan

| # | Capability | Change | Status |
|---|---|---|---|
| 1 | P003-C01 — Console into an instance | `m3-debug-function-apps` | planned |
| 2 | P003-C02 — File browser | `m3-debug-function-apps` | planned |
| 3 | P003-C03 — Environment and processes | `m3-debug-function-apps` | planned |

## Demo

Open a shell in an `orders-api` instance, list `/home/site/wwwroot`, download `host.json`, show the processes and the environment with secrets masked; show the shell refused to a reader.

## Out of scope

Attaching a debugger, memory dumps and profiling (open decision for a later milestone).
