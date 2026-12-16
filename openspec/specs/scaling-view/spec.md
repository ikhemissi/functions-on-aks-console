# scaling-view Specification

## Purpose
An app's instances and what scales them, so that a developer understands why the app runs N instances (P001-C03).

## Requirements

### Requirement: Instances of an app
The app page SHALL list each instance with its state, age, restart count and node (P001-C03-AC1).

#### Scenario: Two instances
- **WHEN** the user opens `orders-api` running 2 instances
- **THEN** two instances are shown with state, age, restarts and node

### Requirement: KEDA scaling shown
For an app with a KEDA ScaledObject, the app page SHALL show the trigger type, the minimum and maximum instances, the trigger's current value and the current instance count (P001-C03-AC2).

#### Scenario: Queue-scaled worker
- **WHEN** the user opens `invoice-worker` scaled by a Storage queue between 0 and 10
- **THEN** the page shows trigger "Storage queue", minimum 0, maximum 10, the queue length and the instance count

#### Scenario: App without KEDA
- **WHEN** the user opens an app without a ScaledObject
- **THEN** the page shows "Fixed number of instances" with the count

### Requirement: Live instance count
The app page SHALL update its instances without a page reload (P001-C03-AC3).

#### Scenario: Scale-out
- **WHEN** 10 messages are added to the worker's queue while its page is open
- **THEN** new instances appear on the page without reloading

### Requirement: Why an instance waits for a node
While an instance has no node, the app page SHALL say why, in plain words, from the scheduler's reason on the instance (P001-C03-AC1, D36).

#### Scenario: No room on the nodes
- **WHEN** the user opens `orders-api` during a restart and a new instance cannot be placed because no node has enough free CPU
- **THEN** the instance's node reads "not placed on a node yet: no node has enough free CPU"
