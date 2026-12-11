# app-discovery Specification

## Purpose
Which Deployments the console shows as Function apps, and the status it gives each one in plain words (P001-C02, ADR-0003).

## Requirements

### Requirement: Function apps found by label
The console SHALL list as Function apps exactly the Deployments carrying the label `functions-console/app` that the user may read (P001-C02-AC1, AC4).

#### Scenario: Sample apps listed
- **WHEN** the operator opens the list with the three sample apps running
- **THEN** three rows show name, namespace, image tag, ready and desired instances, and status

#### Scenario: Unlabelled Deployment
- **WHEN** a Deployment without the label exists in a readable namespace
- **THEN** it is not listed

### Requirement: Plain-word status
The console SHALL give each app one status among Running, Idle, Starting and Failing, with Failing apps listed first and their reason in plain words (P001-C02-AC2, AC3).

#### Scenario: Scaled to zero
- **WHEN** `invoice-worker` has zero desired instances under its ScaledObject
- **THEN** its status is "Idle (scaled to zero)"

#### Scenario: Image not found
- **WHEN** an app's instances wait with ErrImagePull or ImagePullBackOff
- **THEN** its status is Failing with the reason "image not found" and it is listed first

### Requirement: Fresh list
The app list SHALL reflect the cluster within 10 seconds (P001-C02-AC5).

#### Scenario: New app
- **WHEN** a labelled Deployment is created and the user refreshes the list within 10 seconds
- **THEN** the new app is listed
