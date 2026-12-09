# The AKS cluster that runs the sample Function apps and the console (ADR-0001). People reach the API server only with
# their Entra identity, authorised by Azure role assignments (ADR-0002): local accounts are disabled. KEDA scales the
# apps; Workload Identity gives pods Entra tokens without secrets.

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

resource "azurerm_kubernetes_cluster" "main" {
  name                = "aks-${var.environment_name}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  dns_prefix          = "aks-${local.compact_name}-${local.token}"
  sku_tier            = "Free"
  tags                = local.tags

  local_account_disabled    = true
  oidc_issuer_enabled       = true
  workload_identity_enabled = true

  default_node_pool {
    name                        = "system"
    vm_size                     = local.aks_node_vm_size
    node_count                  = local.aks_node_count
    temporary_name_for_rotation = "systemtmp"
    upgrade_settings {
      max_surge = "10%"
    }
  }

  identity {
    type = "SystemAssigned"
  }

  azure_active_directory_role_based_access_control {
    tenant_id          = data.azurerm_client_config.current.tenant_id
    azure_rbac_enabled = true
  }

  workload_autoscaler_profile {
    keda_enabled = true
  }

  # The application routing add-on (managed NGINX) publishes the console (design D4 of m1-see-function-apps).
  web_app_routing {
    dns_zone_ids = []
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
output "AKS_API_SERVER_URL" { value = "https://${azurerm_kubernetes_cluster.main.fqdn}" }
