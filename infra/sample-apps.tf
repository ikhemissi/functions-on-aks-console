# The sample's three fictional Function apps (P001-C06): their host storage and the invoices queue in one Entra-only
# storage account, and one workload identity per app, trusted by the app's Kubernetes service account. The identity of
# invoice-worker is also trusted by the KEDA operator, which reads the queue length with it to scale the app.

locals {
  sample_apps = {
    orders-api     = { namespace = "orders", is_scaled_by_keda = false }
    invoice-worker = { namespace = "invoices", is_scaled_by_keda = true }
    nightly-report = { namespace = "reports", is_scaled_by_keda = false }
  }

  # What the Functions host needs on its storage (keys, leases, timers) and what the apps need on the invoices queue.
  sample_app_roles = ["Storage Blob Data Owner", "Storage Queue Data Contributor", "Storage Table Data Contributor"]

  sample_app_role_assignments = merge([
    for app in keys(local.sample_apps) : {
      for role in local.sample_app_roles : "${app}-${role}" => { app = app, role = role }
    }
  ]...)

  sample_app_federations = merge([
    for app, config in local.sample_apps : merge(
      { "${app}-service-account" = { app = app, subject = "system:serviceaccount:${config.namespace}:${app}" } },
      config.is_scaled_by_keda ? { "${app}-keda-operator" = { app = app, subject = "system:serviceaccount:kube-system:keda-operator" } } : {}
    )
  ]...)
}

module "sample_storage" {
  source              = "./modules/storage-account"
  name                = "st${local.compact_name}apps${local.token}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  tags                = local.tags
  private_endpoint    = local.private_endpoint
  # The Functions hosts use blobs, queues and tables (ADR-0005: reached only through the network).
  private_endpoint_services     = ["blob", "queue", "table"]
  public_network_access_enabled = false
}

resource "azurerm_storage_queue" "invoices" {
  name               = "invoices"
  storage_account_id = module.sample_storage.id
}

resource "azurerm_user_assigned_identity" "sample_app" {
  for_each            = local.sample_apps
  name                = "id-${each.key}-${var.environment_name}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  tags                = local.tags
}

resource "azurerm_federated_identity_credential" "sample_app" {
  for_each            = local.sample_app_federations
  name                = each.key
  resource_group_name = azurerm_resource_group.main.name
  parent_id           = azurerm_user_assigned_identity.sample_app[each.value.app].id
  issuer              = azurerm_kubernetes_cluster.main.oidc_issuer_url
  subject             = each.value.subject
  audience            = ["api://AzureADTokenExchange"]
}

resource "azurerm_role_assignment" "sample_app" {
  for_each             = local.sample_app_role_assignments
  scope                = module.sample_storage.id
  role_definition_name = each.value.role
  principal_id         = azurerm_user_assigned_identity.sample_app[each.value.app].principal_id
  principal_type       = "ServicePrincipal"
}

# The deployer sends test messages to the invoices queue (infra/scripts/send-sample-traffic.sh).
resource "azurerm_role_assignment" "deployer_sample_queue" {
  scope                = module.sample_storage.id
  role_definition_name = "Storage Queue Data Contributor"
  principal_id         = data.azurerm_client_config.current.object_id
}

# The cluster's nodes pull the images azd builds in the registry.
resource "azurerm_role_assignment" "cluster_acr_pull" {
  scope                = module.container_registry.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_kubernetes_cluster.main.kubelet_identity[0].object_id
  principal_type       = "ServicePrincipal"
}

output "SAMPLE_STORAGE_ACCOUNT" { value = module.sample_storage.name }
output "ORDERS_API_CLIENT_ID" { value = azurerm_user_assigned_identity.sample_app["orders-api"].client_id }
output "INVOICE_WORKER_CLIENT_ID" { value = azurerm_user_assigned_identity.sample_app["invoice-worker"].client_id }
output "NIGHTLY_REPORT_CLIENT_ID" { value = azurerm_user_assigned_identity.sample_app["nightly-report"].client_id }
