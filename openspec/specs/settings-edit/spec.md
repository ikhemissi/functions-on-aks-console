# settings-edit Specification

## Purpose

Settings an operator adds or changes in the console, kept by the console across deployments, while the deployment's own settings and secrets stay read-only (P002-C03, ADR-0006).

## Requirements

### Requirement: Console settings kept across deploys
Settings edited in the console SHALL be stored in the ConfigMap `<app>-console-settings` of the app's namespace, which the app references with `envFrom` (P002-C03-AC1, AC4).

#### Scenario: Add a setting
- **WHEN** the operator adds `ORDERS_CURRENCY=EUR` to `orders-api` and confirms the restart
- **THEN** the instances run with it, and the setting shows "set in the console"

#### Scenario: Deploy again
- **WHEN** the app's pipeline deploys it again
- **THEN** the setting added in the console is still in effect

### Requirement: Deployment settings and secrets read-only
The console MUST NOT change a setting the Deployment sets or a secret-backed setting; it says where each is managed (P002-C03-AC2, AC3).

#### Scenario: Setting from the deployment
- **WHEN** the operator tries to add or change `FUNCTIONS_WORKER_RUNTIME`
- **THEN** it is refused with "set by the deployment; change it in the app's pipeline"

#### Scenario: Secret-backed setting
- **WHEN** the operator opens a secret-backed setting
- **THEN** it is read-only with "managed where the Secret is managed"

### Requirement: Opting in
An app whose Deployment does not reference its console ConfigMap SHALL show its settings read-only with the manifest line to add (P002-C03-AC5).

#### Scenario: App without the reference
- **WHEN** the operator opens the settings of an app that does not opt in
- **THEN** they are read-only and the page shows the `envFrom` line to add
