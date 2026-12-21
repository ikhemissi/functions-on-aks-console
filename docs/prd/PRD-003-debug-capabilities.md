# PRD-003 — Debug: capabilities

**Planned** on 2026-12-16 (OpenSpec change `m3-debug-function-apps`). Identifiers are stable: never renumber (see [README](README.md)).

## P003-C01 — Console into an instance

**Outcome:** a user with the debugger role runs commands in a running instance from the browser, one at a time, like Kudu's CMD console.

- **P003-C01-US1:** As an app developer, I want a shell in my app's instance so that I check files, network and settings where the code runs.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | A debugger and a running `orders-api` instance | They open the console and run `ls /home/site/wwwroot` | The output appears within 2 seconds |
| AC2 | A user without the debugger role (reader or operator) | They try to open a console | It is refused with the role needed |
| AC3 | A console unused for 10 minutes, or a command running 5 minutes (30 seconds without JavaScript) | — | The console is closed or the command stopped in the instance, and the user is told |
| AC4 | Any command, or a stop | It runs | The cluster's audit log records the user's identity and the command |
| AC5 | A debugger running `tail -f` on a log file | They watch, then press Stop or Ctrl+C | The lines appear as they are written; the command ends in the instance and the console takes the next one |

## P003-C02 — File browser

**Outcome:** a debugger browses an instance's files and downloads one (up to 100 MB), like Kudu's file browser.

- **P003-C02-US1:** As an app developer, I want to browse and download files of an instance so that I check what was deployed.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | An `orders-api` instance | The debugger opens `/home/site/wwwroot` and downloads `host.json` | The listing (name, size, date) and the file's exact content |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Upload or edit files | Decided: no, an instance's files are replaced at the next restart; downloads up to 100 MB (D39) | Owner, 2026-12-16 |

## P003-C03 — Environment and processes

**Outcome:** a debugger sees an instance's actual environment and its processes, like Kudu's environment page and process explorer.

- **P003-C03-US1:** As an app developer, I want to see the processes of an instance and their memory so that I spot a runaway worker.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | An `orders-api` instance | The debugger opens its processes | Process id, command, CPU and memory, refreshed every 5 seconds |
| AC2 | The environment page | It is shown | The main process's actual environment, values that may come from Secrets masked (D40) |
