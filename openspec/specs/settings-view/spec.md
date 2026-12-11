# settings-view Specification

## Purpose
An app's settings as Kudu shows its environment: names, sources and plain values, secret values masked (P001-C05).

## Requirements

### Requirement: Settings with their source
The settings page SHALL show each setting's name, its source (plain, config map, secret) and plain values (P001-C05-AC1).

#### Scenario: Mixed settings
- **WHEN** the developer opens the settings of `orders-api`
- **THEN** each setting is shown with its source, plain values in clear, secret values as "••••"

### Requirement: Secret values masked
The console MUST NOT show a secret's value to a user whose roles do not grant reading secrets (P001-C05-AC2).

#### Scenario: Reader tries to reveal
- **WHEN** a user with the console reader role only asks to reveal a secret value
- **THEN** the value stays masked and the console says the role grants no access to secrets

### Requirement: Identity-only sample settings
The sample apps' settings MUST hold no key, password or connection string for an Azure service (P001-C05-AC3).

#### Scenario: Sample manifests checked
- **WHEN** the automated check scans the sample apps' manifests and settings
- **THEN** it finds no key, password or connection string
