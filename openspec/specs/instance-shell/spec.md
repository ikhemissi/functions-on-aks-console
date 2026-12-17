# instance-shell Specification

## Purpose

Commands run one at a time in a running instance from the browser, as the person with the debugger role, with limits and an audit entry per command, like Kudu's CMD console (P003-C01, ADR-0007).

## Requirements

### Requirement: Commands in a running instance
A user with the debugger role SHALL run one command at a time in a chosen running instance of an app, from the browser, and see its output and exit code within 2 seconds for a quick command (P003-C01-AC1).

#### Scenario: List the app's files
- **WHEN** a debugger opens the console of an `orders-api` instance and runs `ls /home/site/wwwroot`
- **THEN** `function_app.py`, `host.json`, `orders.py` and `requirements.txt` appear with exit code 0 within 2 seconds

#### Scenario: Working directory kept between commands
- **WHEN** the debugger runs `cd /home/site/wwwroot` and then `cat host.json`
- **THEN** the second command runs in `/home/site/wwwroot` and shows the file, and the prompt shows that directory

### Requirement: Shell refused without the debugger role
The console MUST refuse to open a console, browse files or show the environment for a user whose roles do not allow `pods/exec` in the app's namespace, and say which role is needed (P003-C01-AC2).

#### Scenario: Reader
- **WHEN** a user with only the reader role on `orders` opens the console of an `orders-api` instance
- **THEN** the page says the debugger role is needed and no command can be sent

#### Scenario: Operator without the debugger role
- **WHEN** a user with the operator role but not the debugger role opens the console
- **THEN** it is refused the same way

### Requirement: Limits on commands and sessions
A command MUST stop after 30 seconds and its output MUST be cut at 1 MB, each with a note; a console unused for 10 minutes MUST close and say so (P003-C01-AC3).

#### Scenario: Long command
- **WHEN** the debugger runs `sleep 60`
- **THEN** after 30 seconds the console reports that the command was stopped at the limit

#### Scenario: Idle console
- **WHEN** no command is sent for 10 minutes
- **THEN** the console closes, the page says it was idle, and opening it again starts a new one

### Requirement: Each command audited under the user
Each command MUST be its own `exec` call with the user's token, so that the cluster's audit log records the user and the command (P003-C01-AC4, ADR-0002).

#### Scenario: Audit entry
- **WHEN** a debugger runs `ls /home/site/wwwroot`
- **THEN** `AKSAudit` shows a `create` on `pods/exec` for the instance under the user's name, with the command in the request
