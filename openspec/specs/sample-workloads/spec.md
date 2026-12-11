# sample-workloads Specification

## Purpose
The sample's own cluster and three fictional Function apps, deployed and removed with azd, to try the console on (P001-C06).

## Requirements

### Requirement: One-command deployment
`azd up` from a clean clone SHALL create the cluster, the console and the apps `orders-api`, `invoice-worker` and `nightly-report`, and print the console's address (P001-C06-AC1).

#### Scenario: Clean clone
- **WHEN** a reader with the README's prerequisites runs `azd up`
- **THEN** the console and the three apps run and the console's address is printed

### Requirement: Apps do visible work
Each sample app SHALL log its work: `orders-api` per HTTP request, `invoice-worker` per queue message, `nightly-report` per timer run (P001-C06-AC2).

#### Scenario: Each trigger fired
- **WHEN** `orders-api` is called, a message is queued and the timer fires
- **THEN** each app's log shows the corresponding work in the console

### Requirement: Clean teardown
`azd down --purge` SHALL remove everything the sample created (P001-C06-AC3).

#### Scenario: Teardown
- **WHEN** the reader runs `azd down --purge`
- **THEN** no resource of the sample is left in the subscription
