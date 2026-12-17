# The AKS cluster that runs the sample Function apps and the console (ADR-0001). It is private (ADR-0005): the API
# server has only a private endpoint, resolved by a private DNS zone AKS manages, reached from inside the network.
# People reach it only with their Entra identity, authorised by Azure role assignments (ADR-0002): local accounts are
# disabled. KEDA scales the apps; Workload Identity gives pods Entra tokens without secrets.

variable "aks_node_vm_size" {
  description = "VM size of the cluster's nodes (AKS_NODE_VM_SIZE). Empty: Standard_D2as_v7."
  type        = string
  default     = ""
}

variable "aks_node_count" {
  description = "Number of nodes (AKS_NODE_COUNT). Empty: 2."
  type        = string
  default     = ""
}

locals {
  aks_node_vm_size = coalesce(var.aks_node_vm_size, "Standard_D2as_v7")
  aks_node_count   = tonumber(coalesce(var.aks_node_count, "2"))
}

# The control plane's own identity, given its rights on the network before the cluster exists: it creates the internal
# load balancer of the console in the nodes' subnet.
resource "azurerm_user_assigned_identity" "aks_control_plane" {
  name                = "id-aks-${var.environment_name}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  tags                = local.tags
}

resource "azurerm_role_assignment" "aks_control_plane_network" {
  scope                = module.network.virtual_network_id
  role_definition_name = "Network Contributor"
  principal_id         = azurerm_user_assigned_identity.aks_control_plane.principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_kubernetes_cluster" "main" {
  name                = "aks-${var.environment_name}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  dns_prefix          = "aks-${local.compact_name}-${local.token}"
  sku_tier            = "Free"
  tags                = local.tags

  depends_on = [azurerm_role_assignment.aks_control_plane_network, azurerm_subnet_network_security_group_association.main]

  lifecycle {
    # Microsoft Defender for Containers may be turned on by the subscription's policy, outside this root; the sample
    # neither enables nor removes it (D42).
    ignore_changes = [microsoft_defender]
  }

  private_cluster_enabled   = true
  private_dns_zone_id       = "System"
  local_account_disabled    = true
  oidc_issuer_enabled       = true
  workload_identity_enabled = true

  default_node_pool {
    name                        = "system"
    vm_size                     = local.aks_node_vm_size
    node_count                  = local.aks_node_count
    temporary_name_for_rotation = "systemtmp"
    vnet_subnet_id              = local.network.subnet_ids["aks-nodes"]
    upgrade_settings {
      max_surge = "10%"
    }
  }

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.aks_control_plane.id]
  }

  # Pods get addresses outside the network's range, so the network needs room only for the nodes.
  network_profile {
    network_plugin      = "azure"
    network_plugin_mode = "overlay"
    pod_cidr            = local.aks_pod_cidr
    service_cidr        = "10.41.0.0/16"
    dns_service_ip      = "10.41.0.10"
    load_balancer_sku   = "standard"
  }

  azure_active_directory_role_based_access_control {
    tenant_id          = data.azurerm_client_config.current.tenant_id
    azure_rbac_enabled = true
  }

  workload_autoscaler_profile {
    keda_enabled = true
  }

  # The application routing add-on (managed NGINX) serves the console on an internal load balancer (design D4).
  web_app_routing {
    dns_zone_ids = []
    # Private only (ADR-0005): the add-on's NGINX gets an internal load balancer, not a public one.
    default_nginx_controller = "Internal"
  }

  # Container Insights' agent, authenticated with a managed identity (no workspace key); what it collects is set by the
  # data collection rule in infra/observability.tf (design D2).
  oms_agent {
    log_analytics_workspace_id      = module.monitoring.log_analytics_workspace_id
    msi_auth_for_monitoring_enabled = true
  }
}

# The deployer applies the Kubernetes manifests (azd deploy) as themselves.
resource "azurerm_role_assignment" "deployer_cluster_admin" {
  scope                = azurerm_kubernetes_cluster.main.id
  role_definition_name = "Azure Kubernetes Service RBAC Cluster Admin"
  principal_id         = data.azurerm_client_config.current.object_id
}

output "AZURE_AKS_CLUSTER_NAME" { value = azurerm_kubernetes_cluster.main.name }
output "AKS_OIDC_ISSUER_URL" { value = azurerm_kubernetes_cluster.main.oidc_issuer_url }
output "AKS_API_SERVER_URL" { value = "https://${azurerm_kubernetes_cluster.main.private_fqdn}" }
