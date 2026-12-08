# PRD-003 — Debug: capabilities

**Draft:** stories and headline acceptance criteria; detailed when the milestone is planned. Identifiers are stable: never renumber (see [README](README.md)).

## P003-C01 — Console into an instance

**Outcome:** an operator runs commands in a running instance from the browser.

- **P003-C01-US1:** As an app developer, I want a shell in my app's instance so that I check files, network and settings where the code runs.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | An operator and a running `orders-api` instance | They open the console and run `ls /home/site/wwwroot` | The output appears within 2 seconds |
| AC2 | A user with the reader role only | They try to open a console | It is refused with the reason |
| AC3 | A console idle for 15 minutes | — | It is closed, and the user is told |
| AC4 | Any console session | It is opened | The cluster's audit log records the user's identity |

## P003-C02 — File browser

**Outcome:** an operator browses an instance's files and downloads one, like Kudu's file browser.

- **P003-C02-US1:** As an app developer, I want to browse and download files of an instance so that I check what was deployed.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | An `orders-api` instance | The operator opens `/home/site/wwwroot` and downloads `host.json` | The listing (name, size, date) and the file's exact content |

**Open decisions**

| Decision | Proposed default | Who decides |
|---|---|---|
| Upload or edit files | No: an instance's files are replaced at the next restart | Owner |

## P003-C03 — Environment and processes

**Outcome:** a user sees an instance's environment and processes, like Kudu's environment page and process explorer.

- **P003-C03-US1:** As an app developer, I want to see the processes of an instance and their memory so that I spot a runaway worker.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | An `orders-api` instance | The operator opens its processes | Process id, command, CPU and memory, refreshed every 5 seconds |
| AC2 | The environment page | It is shown | Values from secrets are masked |
