# instance-files Specification

## Purpose

Browsing and downloading the files of a running instance, without upload or edit, with paths passed as arguments, like Kudu's file browser (P003-C02).

## Requirements

### Requirement: Browse an instance's files
A user with the debugger role SHALL list a directory of a running instance, with each entry's name, type, size and modification date, and open subdirectories and the parent directory (P003-C02-AC1).

#### Scenario: App directory
- **WHEN** a debugger opens the files of an `orders-api` instance at `/home/site/wwwroot`
- **THEN** the page lists `host.json` and the other files with size and date, directories first

### Requirement: Download a file
A user with the debugger role SHALL download a regular file of up to 100 MB with its exact content; larger files and other types MUST be refused with the reason. Files cannot be uploaded or edited (P003-C02-AC1, PRD-003 decision).

#### Scenario: host.json
- **WHEN** the debugger downloads `/home/site/wwwroot/host.json`
- **THEN** the browser receives a file byte-for-byte equal to the one in the instance

#### Scenario: File too large
- **WHEN** the debugger downloads a file larger than 100 MB
- **THEN** the download is refused with the file's size and the limit

### Requirement: Paths passed as arguments
The console MUST pass file paths to the instance as command arguments, never through a shell, so that a file name cannot run a command.

#### Scenario: File name with shell characters
- **WHEN** the debugger opens a file named `a;rm -rf x`
- **THEN** the console reads that file and runs nothing else
