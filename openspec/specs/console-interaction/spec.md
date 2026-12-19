# console-interaction Specification

## Purpose
How the console answers the user: dialogs that say what a change will do, snackbars, role banners, the settings editor, an instance's tools menu, the terminal-like console, the log toolbar and refreshed instances (P005-C02, P005-C03).

## Requirements

### Requirement: Dialogs say what will happen
Changes SHALL be confirmed in a dialog that states the effect (for a restart, the number of instances and that they are replaced one at a time); cancelling changes nothing. Without JavaScript, the form posts as before (P005-C02-AC1).

#### Scenario: Restart
- **WHEN** an operator clicks Restart on `orders-api` with 2 instances
- **THEN** a dialog says the 2 instances are replaced one at a time, and the restart is posted only after "Restart" in the dialog

### Requirement: Results as snackbars
The outcome of a change SHALL appear as a snackbar that closes by itself after a few seconds; a refusal stays until dismissed (P005-C02-AC2).

#### Scenario: Settings saved
- **WHEN** an operator saves settings
- **THEN** a snackbar says the settings were saved and the app is restarting

### Requirement: Roles explained once
A section whose changes the user's role does not allow SHALL show one banner naming the role needed, and its controls disabled with a tooltip, keeping the existing refusal texts (P005-C02-AC3).

#### Scenario: Reader
- **WHEN** a reader on `orders` opens `orders-api`
- **THEN** one banner says their role allows reading only, and Restart is disabled with the tooltip "Your role on this namespace does not allow changes."

### Requirement: Key/value settings editor
Settings set in the console SHALL be edited as rows of name and value, with add and remove; deployment and secret settings are listed read-only with their source; the posted form keeps its current format (P005-C02-AC4).

#### Scenario: Add a setting
- **WHEN** an operator adds a row `ORDERS_DISCOUNT_PERCENT` = `5` and saves
- **THEN** the setting is saved as before (ADR-0006)

### Requirement: Instance tools one click away
Each instance row SHALL have a menu with Console, Files and Environment & processes (P005-C03-AC1).

#### Scenario: Menu
- **WHEN** the user opens the menu of an `orders-api` instance
- **THEN** the three tools are listed, linking to that instance

### Requirement: Terminal-like console
The command console SHALL show the commands and their output as a dark monospace transcript with a prompt; Enter runs the command, ↑ and ↓ move through the commands run in this console (P005-C03-AC2).

#### Scenario: Recall
- **WHEN** the user ran `ls` and presses ↑ in the empty prompt
- **THEN** the prompt shows `ls`

### Requirement: Log toolbar
The log stream SHALL offer a filter by instance, a search that highlights matches, pause and resume, and line wrapping on or off (P005-C03-AC3).

#### Scenario: Filter and pause
- **WHEN** the user filters on one instance and pauses
- **THEN** only that instance's lines are shown and no new line appears until resumed

### Requirement: Readable times, fresh instances
Ages and times SHALL be relative with the exact UTC time on hover, and the instances table SHALL refresh every 10 seconds while visible (P005-C03-AC4).

#### Scenario: Instance age
- **WHEN** an instance started 38 minutes ago
- **THEN** its age reads "38 min" and its tooltip the UTC start time
