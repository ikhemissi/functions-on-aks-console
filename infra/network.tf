# The sample's virtual network (ADR-0005, private only): one subnet per part, the private DNS zones the private
# endpoints register in, and the objects the module calls read (local.network, local.private_endpoint).
# Replaces the skeleton's network-less file, as it instructed.

locals {
  aks_pod_cidr = "192.168.0.0/16"
}

module "network" {
  source              = "./modules/network"
  name                = "vnet-${var.environment_name}-${local.token}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  tags                = local.tags
  address_space       = "10.40.0.0/16"
  subnets = {
    aks-nodes = {
      address_prefix = "10.40.0.0/22"
    }
    private-endpoints = {
      address_prefix = "10.40.4.0/24"
    }
    AzureBastionSubnet = {
      address_prefix = "10.40.5.0/26"
    }
    jumpbox = {
      address_prefix          = "10.40.5.64/27"
      default_outbound_access = false
    }
    # The reaper's outbound path into the network (Flex Consumption virtual network integration).
    reaper = {
      address_prefix = "10.40.5.96/27"
      delegation     = "Microsoft.App/environments"
    }
  }
  private_dns_zones = [
    "privatelink.azurecr.io",
    "privatelink.blob.core.windows.net",
    "privatelink.queue.core.windows.net",
    "privatelink.table.core.windows.net",
    "privatelink.vaultcore.azure.net",
    "privatelink.azurewebsites.net",
  ]
}

locals {
  network = {
    subnet_ids              = module.network.subnet_ids
    subnet_address_prefixes = module.network.subnet_address_prefixes
  }
  private_endpoint = {
    subnet_id            = module.network.subnet_ids["private-endpoints"]
    private_dns_zone_ids = module.network.private_dns_zone_ids
  }
}

output "AZURE_VNET_NAME" { value = "vnet-${var.environment_name}-${local.token}" }
