# app-telemetry Specification

## Purpose
The sample Function apps send their Functions telemetry to Application Insights with Entra authentication through their workload identities, no key, each app named in its own telemetry (P004-C01, V28).

## Requirements

### Requirement: Functions telemetry without keys
Each sample app SHALL send its Functions host telemetry (requests, dependencies, exceptions, traces) to the sample's Application Insights, authenticated with Entra through its own workload identity; no instrumentation key or secret is used (P004-C01, ADR-0005).

#### Scenario: An order
- **WHEN** an order is posted to `orders-api`
- **THEN** a request for the `create_order` function appears in Application Insights within 5 minutes, with its duration and the app's role name

#### Scenario: Ingestion refuses keys
- **WHEN** telemetry is sent with the connection string alone, without Entra authentication
- **THEN** Application Insights does not accept it, since local authentication is disabled

### Requirement: Failures with their cause
A failed function execution SHALL appear as a failed request with its exception message and a link to its end-to-end trace (P004-C02-AC1).

#### Scenario: Malformed invoice requests
- **WHEN** 5 malformed messages are queued for `invoice-worker`
- **THEN** 25 failed executions are recorded (each message is tried 5 times before the poison queue), each with its exception message

### Requirement: Instances, restarts and requests over time
The cluster SHALL record, for the app namespaces only, each pod's state and restarts, the Kubernetes events and each container's requested CPU and memory, without collecting container logs (P004-C01-AC1, P004-C02-AC2, P004-C03).

#### Scenario: Crash restart
- **WHEN** an `orders-api` instance restarts after its container exits
- **THEN** the restart and its reason (for example `Error` or `OOMKilled`) are recorded with the time
