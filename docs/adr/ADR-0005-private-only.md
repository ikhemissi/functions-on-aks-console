# ADR-0005 — Private only: no public endpoint, operators reach the network through Bastion

**Status:** accepted · **Date:** 2026-12-10 (decided by the owner on 2026-12-09)

## Context

The sample is for companies that run Azure Functions on AKS ([PRD-000](../prd/PRD-000-product-overview.md)). They run their clusters inside a virtual network, with private API servers and private endpoints, under the same security rules for every tool they add. A console that gives shells into running apps must follow those rules too. The first environment of 2026-12-09 had public endpoints, all Entra-only: the API server, the storage account, the registry and Key Vault. It was torn down for this decision.

## Decision

Nothing the sample creates has a public endpoint, except the one listed below.

- **One virtual network.** It has subnets for the cluster's nodes, the private endpoints, the jumpbox and Azure Bastion. Every subnet gets its own network security group.
- **The AKS cluster is private.** Its API server is reached only through a private endpoint, resolved by a private DNS zone ([private clusters](https://learn.microsoft.com/en-us/azure/aks/private-clusters)).
- **Storage, Key Vault and the container registry have public access off.** They are reached through private endpoints and private DNS zones. The registry is Premium, as private endpoints require ([registry private link](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-private-link)).
- **The console sits behind an internal load balancer.** It uses the application routing add-on's NGINX with an internal address ([application routing configuration](https://learn.microsoft.com/en-us/azure/aks/app-routing-nginx-configuration)).
- **Operators and the deployer reach the network through Azure Bastion, opened on demand, and a Linux jumpbox** with no public IP and Entra sign-in. That is where `kubectl`, `azd deploy` and the image builds run ([native client tunnel](https://learn.microsoft.com/en-us/azure/bastion/connect-vm-native-client-linux)). A reaper removes Bastion after the session.
- **The sample opens the console through a Bastion tunnel at `http://localhost:<port>`.** Entra accepts `http` redirect URIs for `localhost` only ([redirect URI rules](https://learn.microsoft.com/en-us/entra/identity-platform/reply-url)). A company puts its own internal name and certificate in front instead.
- **Exception: monitoring ingestion.** Log Analytics and Application Insights receive telemetry on their public endpoints, with Entra authentication only and local authentication off. The owner chose this over an Azure Monitor Private Link Scope ([private link for Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/private-link-security)), which a company can add without changing the console.

This amends [ADR-0001](ADR-0001-web-console-in-the-cluster.md). The console is still a web app in the cluster it manages, but it is reached from inside the network, not at a public HTTPS address.

## Why hard to reverse

A cluster cannot become private in place: changing this means recreating the cluster and redeploying every app. Private endpoints, DNS zones, the registry's SKU and the way images are built and deployed (from inside the network) all follow from it, as do the app registration's redirect URIs and the demo runbook.

## Consequences

- **Every operation runs from inside the network.** The deployer opens a Bastion session (the hourly cost is paid only while a session is open) and works on the jumpbox. azd's remote build is refused by a registry whose public access is off, so images are built on the jumpbox and pushed through the private endpoint.
- **CI stays offline**, as it already is: no pipeline step needs the private network.
- **The on-behalf-of exchange is unchanged** ([ADR-0002](ADR-0002-act-as-the-signed-in-user.md)). Entra sign-in is a public service and is reached from the browser, not by the console's pods. Whether the pods reach Entra's token endpoint through the cluster's outbound path is expected and is re-checked (V4).
- **Tenant policies may attach network security groups to subnets that have none.** Each subnet's association is created in the same apply as the subnet.

## Alternatives

| Option | Why not |
|---|---|
| Public endpoints with Entra only (the first environment) | Not how the target companies run AKS; a public API server and a public console are refused by their security rules |
| API Server VNet Integration with public access disabled | Newer and switchable in place, but the private cluster is the pattern companies already use (owner's choice, 2026-12-09) |
| Point-to-site VPN for operators | A standing gateway and about an hour to create; Bastion on demand costs only during sessions |
| Azure Monitor Private Link Scope | More resources and DNS for the sample; left to the companies that need it (owner's choice) |
| ACR dedicated agent pool in the network, to keep remote builds | A standing cost and untested; building on the jumpbox works (the sibling spike's phase 2) |
