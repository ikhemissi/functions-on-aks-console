# The registry azd builds the services' images in (remote build: no local Docker needed), and the identity the
# container apps pull them with.

module "container_registry" {
  source              = "./modules/container-registry"
  name                = "cr${local.compact_name}${local.token}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  tags                = local.tags
  private_endpoint    = local.private_endpoint
  # Public only when the project has no private endpoint (no virtual network).
  public_network_access_enabled = local.private_endpoint == null
}

output "AZURE_CONTAINER_REGISTRY_ENDPOINT" { value = module.container_registry.login_server }
