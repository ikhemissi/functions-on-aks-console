# log-streaming Specification

## Purpose
Live and previous logs of every instance of an app in one view, like the Kudu log stream (P001-C04).

## Requirements

### Requirement: Merged live stream
The console SHALL stream the logs of all instances of an app in one view, each line tagged with its instance, within 5 seconds of being written (P001-C04-AC1).

#### Scenario: Three instances
- **WHEN** the user opens the log stream of `invoice-worker` running 3 instances
- **THEN** lines from the 3 instances arrive within 5 seconds, each tagged with its instance

### Requirement: Instances join the stream
New instances SHALL join an open stream without a reload (P001-C04-AC2).

#### Scenario: Scale-out during streaming
- **WHEN** an instance is added while the stream is open
- **THEN** its lines appear in the stream

### Requirement: Previous logs
The console SHALL show the last 500 lines written before an instance's latest restart (P001-C04-AC3).

#### Scenario: Crashed instance
- **WHEN** the user opens the previous logs of an instance that restarted
- **THEN** the last 500 lines before the restart are shown

### Requirement: Streams closed
The console MUST close its streams to the cluster within 30 seconds after the user leaves the page (P001-C04-AC4).

#### Scenario: Page left
- **WHEN** the user closes the log page after 30 minutes of streaming
- **THEN** the console's log connections for that page are closed within 30 seconds
