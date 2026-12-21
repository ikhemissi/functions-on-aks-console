# instance-shell Specification

## Purpose

Commands run one at a time in a running instance from the browser, as the person with the debugger role, with limits and an audit entry per command, like Kudu's CMD console (P003-C01, ADR-0007).

## Requirements

### Requirement: Commands in a running instance
A user with the debugger role SHALL run one command at a time in a chosen running instance of an app, from the browser, and see its output as it comes, then its exit code; a quick command's output appears within 2 seconds. Without JavaScript, the output SHALL appear when the command ends (P003-C01-AC1, AC5).

#### Scenario: List the app's files
- **WHEN** a debugger opens the console of an `orders-api` instance and runs `ls /home/site/wwwroot`
- **THEN** `function_app.py`, `host.json`, `orders.py` and `requirements.txt` appear with exit code 0 within 2 seconds

#### Scenario: Output as it comes
- **WHEN** the debugger runs `for i in 1 2 3; do echo $i; sleep 2; done`
- **THEN** each number appears about 2 seconds after the previous one, before the exit code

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
A command MUST be stopped after 5 minutes (30 seconds when posted without JavaScript) and its output MUST be cut at 1 MB, each with a note, and a command stopped at a limit MUST end in the instance; a console unused for 10 minutes MUST close and say so (P003-C01-AC3).

#### Scenario: Long command
- **WHEN** the debugger runs `sleep 600`
- **THEN** after 5 minutes the console reports that the command was stopped at the limit, and the instance's processes no longer show it

#### Scenario: Silent command
- **WHEN** the debugger runs `sleep 90`
- **THEN** the console still waits for it and shows exit code 0 after about 90 seconds

#### Scenario: Idle console
- **WHEN** no command is sent for 10 minutes
- **THEN** the console closes, the page says it was idle, and opening it again starts a new one

### Requirement: Each command audited under the user
Each command, and each stop of a command, MUST be its own `exec` call with the user's token, so that the cluster's audit log records the user and the command (P003-C01-AC4, ADR-0002).

#### Scenario: Audit entry
- **WHEN** a debugger runs `ls /home/site/wwwroot`
- **THEN** `AKSAudit` shows a `create` on `pods/exec` for the instance under the user's name, with the command in the request

#### Scenario: Audited stop
- **WHEN** a debugger stops a running `tail -f` with Ctrl+C
- **THEN** `AKSAudit` shows the command and then the stop, each a `create` on `pods/exec` under the user's name

### Requirement: Stopping a running command
While a command runs, the user SHALL stop it with a Stop button or Ctrl+C in the prompt; the command MUST end in the instance, with its children, and the console SHALL say it was stopped and accept the next command (P003-C01-AC5).

#### Scenario: Ctrl+C on tail -f
- **WHEN** the debugger runs `tail -f /tmp/app.log` and presses Ctrl+C after its first lines
- **THEN** the console shows those lines, says the command was stopped, and the instance's processes no longer show `tail`

#### Scenario: Command that ignores SIGINT
- **WHEN** the debugger stops `sh -c 'trap "" INT; sleep 600'`
- **THEN** the command ends within about 2 more seconds and the console says it was stopped
