# PRD-003 — Debug: console, files, environment and processes

**Status:** delivered (2026-12-17) · **Capabilities:** [PRD-003-debug-capabilities.md](PRD-003-debug-capabilities.md)

## Goal

A developer opens a shell in a running instance of their app, browses its files and sees its environment and processes, as Kudu's debug console and process explorer allow, from the browser and as themselves.

## Users

| User | What they need from this milestone |
|---|---|
| App developer | Look inside a running instance to diagnose a problem |
| Platform operator | Shell access limited to people with the debugger role, and every command traceable |

## Prerequisites

M2 delivered; shells, files and processes need the *Functions console debugger* role, separate from the operator role ([ADR-0007](../adr/ADR-0007-debugger-role-for-exec.md)).

## Delivery plan

| # | Capability | Change | Status |
|---|---|---|---|
| 1 | P003-C01 — Console into an instance | `m3-debug-function-apps` | delivered |
| 2 | P003-C02 — File browser | `m3-debug-function-apps` | delivered |
| 3 | P003-C03 — Environment and processes | `m3-debug-function-apps` | delivered |

## Demo

Open a shell in an `orders-api` instance, list `/home/site/wwwroot`, download `host.json`, show the processes and the environment with secrets masked; show the shell refused to a reader and the commands in the audit log under the person's name.

## Out of scope

Attaching a debugger, memory dumps and profiling (open decision for a later milestone).
