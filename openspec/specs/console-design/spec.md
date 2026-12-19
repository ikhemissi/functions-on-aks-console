# console-design Specification

## Purpose
The console's look on every page: one set of design tokens in light and dark, the failing app first, each app's functions and triggers, and nothing loaded from the internet (P005-C01, D48, D49, D51).

## Requirements

### Requirement: One look on every page
Every page SHALL use the console's design tokens (colour roles, shapes, elevation, type scale), a top app bar with the console's logo and name, the cluster, a refresh of the current page and the signed-in user's name and user name, and breadcrumbs below it (P005-C01-AC3, D48).

#### Scenario: App page
- **WHEN** a user opens `orders-api`
- **THEN** the page shows the top app bar, the breadcrumbs "Function apps › orders", the app's status chip, Logs and History in the header, the tabs Overview (scaling and instances) and Settings

### Requirement: Each app's functions and triggers
The app list SHALL show each app's trigger and the app page its functions with their triggers, as the team declares them in the Deployment's `functions-console/functions` annotation; an app without the annotation SHALL show the scalers KEDA uses, or that its functions are not declared and how to declare them (P005-C01-AC6, D51).

#### Scenario: Declared and undeclared apps
- **WHEN** `orders-api` declares `create_order: HTTP POST /api/orders`, `invoice-worker` declares nothing and is scaled by a KEDA queue scaler, and `nightly-report` declares nothing
- **THEN** the list shows "HTTP POST /api/orders", "Storage queue (KEDA)" and "Not declared", and the page of `orders-api` lists `create_order` with its trigger

### Requirement: The failing app stands out
The app list SHALL show a summary of apps, running instances and failing apps, and each app's status as a coloured chip, failing apps first (P005-C01-AC1).

#### Scenario: One failing app
- **WHEN** one of three apps is failing
- **THEN** the summary shows 1 failing in the error colour and that app is the first row, with its reason in the chip

### Requirement: Light and dark
Pages SHALL follow the system's light or dark preference, with text contrast of at least 4.5:1 in both (P005-C01-AC2).

#### Scenario: Dark system
- **WHEN** the browser prefers dark colours
- **THEN** every page uses the dark colour roles

### Requirement: Nothing from the internet
Pages SHALL load only the console's own assets: no font, icon, style or script from another origin (P005-C01-AC5, ADR-0005).

#### Scenario: Private cluster
- **WHEN** any page is rendered
- **THEN** every `src` and `href` of a stylesheet, script, image or font is a path on the console

### Requirement: Fits a laptop screen
At 900 pixels wide and more, pages SHALL not scroll horizontally; wide tables scroll inside their card (P005-C01-AC4).

#### Scenario: Split screen
- **WHEN** the window is 900 pixels wide
- **THEN** the app page has no horizontal scroll bar
