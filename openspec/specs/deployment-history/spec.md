# deployment-history Specification

## Purpose

Which image an app ran and when, and its restarts, from what the cluster keeps (P002-C04).

## Requirements

### Requirement: Revisions newest first
The history SHALL list the app's revisions kept by the cluster, newest first, each with image tag, date and revision number, the current one marked (P002-C04-AC1).

#### Scenario: Three deployments
- **WHEN** a user opens the history of an app deployed three times
- **THEN** three entries are shown, newest first, the current one marked

### Requirement: Restarts labelled
A revision with the same image as the one before it SHALL be labelled as a restart or settings change (P002-C04-AC2).

#### Scenario: Restart in the history
- **WHEN** an app was restarted from the console
- **THEN** the history shows that revision as a restart, not as a new image
