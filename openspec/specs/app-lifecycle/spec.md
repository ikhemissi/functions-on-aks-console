# app-lifecycle Specification

## Purpose

Restarting an app and changing its scaling limits from the console, as the operator, with the reason shown to users who may not (P002-C01, P002-C02).

## Requirements

### Requirement: Rolling restart
An operator SHALL restart an app with one confirmation; instances are replaced one by one, as the Deployment's strategy allows (P002-C01-AC1).

#### Scenario: Restart under load
- **WHEN** the operator restarts `orders-api` with 2 instances while orders keep coming, and confirms
- **THEN** the instances are replaced one by one and no order fails

### Requirement: Changes shown only to those allowed
The console SHALL disable each change control the user's role does not allow in the app's namespace, with the reason (P002-C01-AC2).

#### Scenario: Reader opens an app
- **WHEN** a user with the reader role only opens an app of that namespace
- **THEN** restart, scaling and settings controls are disabled with "your role on this namespace does not allow changes"

### Requirement: Changes made as the operator
Every change MUST be made with the operator's own token, so that the cluster's audit log records the operator (P002-C01-AC3).

#### Scenario: Restart audited
- **WHEN** an operator restarts an app
- **THEN** the cluster's audit log shows the patch under the operator's name

### Requirement: Scaling limits
An operator SHALL change the minimum and maximum instances of a KEDA-scaled app, or the instance count of another app, between 0 and 100, the minimum not above the maximum (P002-C02-AC1 to AC3).

#### Scenario: Raise a maximum
- **WHEN** the operator sets `invoice-worker`'s maximum from 10 to 20
- **THEN** the new maximum applies within 30 seconds and is shown

#### Scenario: Invalid limits
- **WHEN** the operator saves a value outside 0–100 or a minimum above the maximum
- **THEN** the change is refused with the reason and nothing is written

### Requirement: Limits reset by the next deploy
The console SHALL state, where limits are changed, that the next deployment of the app resets them to its manifest (P002-C02-AC4).

#### Scenario: Limits saved
- **WHEN** the operator saves new limits
- **THEN** the page says the next deployment resets them
