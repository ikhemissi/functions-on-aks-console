# instance-runtime Specification

## Purpose

The actual environment of a running instance, values that may come from Secrets masked, and its processes refreshed every 5 seconds, like Kudu's environment page and process explorer (P003-C03).

## Requirements

### Requirement: Actual environment of an instance
A user with the debugger role SHALL see the environment of the instance's main process as it runs, sorted by name (P003-C03-AC2).

#### Scenario: Runtime variables
- **WHEN** a debugger opens the environment of an `orders-api` instance
- **THEN** the page shows the declared settings and variables set by the image and by Kubernetes, such as `FUNCTIONS_WORKER_RUNTIME` and `HOSTNAME`

### Requirement: Values that may come from Secrets masked
Values of variables declared from a Secret MUST be masked; when the container takes a whole Secret with `envFrom`, every variable the console cannot attribute to a non-secret source MUST be masked too, with a note (P003-C03-AC2, P001-C05).

#### Scenario: Secret key reference
- **WHEN** a variable is declared with `secretKeyRef`
- **THEN** its value is masked on the environment page

#### Scenario: Whole Secret in envFrom
- **WHEN** the container has `envFrom` with a Secret
- **THEN** every variable not declared in `env`, not from a readable ConfigMap and not set by Kubernetes is masked, with a note that it may come from that Secret

### Requirement: Processes of an instance
A user with the debugger role SHALL see the instance's processes with id, command, CPU and memory, refreshed every 5 seconds while the page is open (P003-C03-AC1).

#### Scenario: Functions host
- **WHEN** a debugger opens the processes of an `orders-api` instance
- **THEN** the Functions host and the Python worker appear with their CPU and memory, and the list refreshes every 5 seconds
