## ADDED Requirements

### Requirement: Why an instance waits for a node
While an instance has no node, the app page SHALL say why, in plain words, from the scheduler's reason on the instance (P001-C03-AC1, D36).

#### Scenario: No room on the nodes
- **WHEN** the user opens `orders-api` during a restart and a new instance cannot be placed because no node has enough free CPU
- **THEN** the instance's node reads "not placed on a node yet: no node has enough free CPU"
