# The Bastion reaper kept private (ADR-0005): no public inbound access to its site, and a private endpoint so that it is
# deployed from the jumpbox. Kept apart from bastion-on-demand.tf, whose function-app-flex module has no such setting.

resource "azapi_update_resource" "bastion_reaper_inbound" {
  type        = "Microsoft.Web/sites@2024-04-01"
  resource_id = module.bastion_reaper.id

  body = {
    properties = {
      publicNetworkAccess = "Disabled"
    }
  }
}

resource "azurerm_private_endpoint" "bastion_reaper" {
  name                = "pe-${module.bastion_reaper.name}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  subnet_id           = local.private_endpoint.subnet_id
  tags                = local.tags

  private_service_connection {
    name                           = module.bastion_reaper.name
    private_connection_resource_id = module.bastion_reaper.id
    subresource_names              = ["sites"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [local.private_endpoint.private_dns_zone_ids["privatelink.azurewebsites.net"]]
  }
}
