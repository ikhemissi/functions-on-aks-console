# ADR-0004 — The console's backend is Python with FastAPI

**Status:** accepted · **Date:** 2026-12-08 (accepted 2026-12-09)

## Context

The console calls the Kubernetes API as the user ([ADR-0002](ADR-0002-act-as-the-signed-in-user.md)), streams logs and shells to the browser over long-lived connections (P001-C04, P003-C01), and must stay small and readable ([AGENTS.md](../../AGENTS.md)). The repository is set up for Python 3.13 with uv and ruff (`pyproject.toml`, CI).

## Decision

The backend is a single Python 3.13 service built with FastAPI, using the Kubernetes Python client for the API server and MSAL for the sign-in and the on-behalf-of exchange. The front end is served by the same service.

## Why hard to reverse

Changing the language means rewriting the whole backend, its tests, its container image and its CI.

## Consequences

- One language for the console and the sample Function apps (if the P001-C06 open decision keeps Python); one toolchain (uv, ruff, pytest).
- WebSocket streaming of logs and shells is supported by FastAPI.
- Package choices beyond these (front-end library, test tools) are reversible and recorded in [the decisions](../DECISIONS.md).

## Alternatives

| Option | Why not |
|---|---|
| .NET (ASP.NET Core) | Fits well, but the repository's toolchain and CI are Python |
| TypeScript (Node) | A second toolchain in the repository for no feature gained |
