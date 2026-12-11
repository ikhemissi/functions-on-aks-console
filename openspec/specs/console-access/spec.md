# console-access Specification

## Purpose
Sign-in to the console and how it acts on the cluster: always as the signed-in user, never with rights of its own (P001-C01, ADR-0002).

## Requirements

### Requirement: Entra sign-in
The console SHALL require an Entra sign-in for every page except its health endpoint (P001-C01-AC1).

#### Scenario: Anonymous visitor
- **WHEN** a visitor who is not signed in opens any console page
- **THEN** they are redirected to the Entra sign-in page and, once signed in, back to the page they asked for

### Requirement: Act as the signed-in user
The console MUST call the AKS API server only with a token obtained on behalf of the signed-in user, and MUST NOT hold Kubernetes rights on Function app namespaces itself (P001-C01-AC2, AC4).

#### Scenario: Namespace-scoped reader
- **WHEN** a user with the console reader role on namespace `orders` only opens the app list
- **THEN** only `orders-api` is listed

#### Scenario: Audit trail
- **WHEN** a signed-in user opens an app page
- **THEN** the cluster's audit log records the requests under the user's identity

### Requirement: No access explained
The console SHALL show an explanation, not an error, when the user may see no Function app (P001-C01-AC3).

#### Scenario: User without a role
- **WHEN** a signed-in user with no role on the cluster opens the app list
- **THEN** an empty list is shown with "You have no access to Function apps on this cluster; ask your platform team"
