# What milestone 4's workbook reads (PRD-004): the sample apps' Functions telemetry in Application Insights, sent with
# their own workload identity (design D1), and Container Insights limited to pod inventory, Kubernetes events and
# container requests in the app namespaces (design D2). Ingestion is Entra-only, the exception of ADR-0005.

locals {
  # Every 5 minutes (default: 1): enough for hourly charts and daily cost shares; its volume is measured (task 5.4).
  container_insights_interval = "5m"
  container_insights_streams  = ["Microsoft-KubePodInventory", "Microsoft-KubeEvents", "Microsoft-Perf"]
  sample_app_namespaces       = sort([for config in values(local.sample_apps) : config.namespace])
}

# Application Insights accepts only Entra-authenticated telemetry: each app's identity may publish to it.
resource "azurerm_role_assignment" "sample_app_telemetry" {
  for_each             = local.sample_apps
  scope                = module.monitoring.application_insights_id
  role_definition_name = "Monitoring Metrics Publisher"
  principal_id         = azurerm_user_assigned_identity.sample_app[each.key].principal_id
  principal_type       = "ServicePrincipal"
}

# The monitoring add-on (infra/aks.tf) collects only what this rule lists: no container logs, since the console
# streams them.
resource "azurerm_monitor_data_collection_rule" "container_insights" {
  name                = "dcr-ci-${var.environment_name}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  tags                = local.tags
  description         = "Container Insights of the sample app namespaces: pods, events and container requests."

  destinations {
    log_analytics {
      name                  = "workspace"
      workspace_resource_id = module.monitoring.log_analytics_workspace_id
    }
  }

  data_flow {
    streams      = local.container_insights_streams
    destinations = ["workspace"]
  }

  data_sources {
    extension {
      name           = "ContainerInsightsExtension"
      extension_name = "ContainerInsights"
      streams        = local.container_insights_streams
      extension_json = jsonencode({
        dataCollectionSettings = {
          interval               = local.container_insights_interval
          namespaceFilteringMode = "Include"
          namespaces             = local.sample_app_namespaces
        }
      })
    }
  }
}

resource "azurerm_monitor_data_collection_rule_association" "container_insights" {
  name                    = "ContainerInsightsExtension"
  target_resource_id      = azurerm_kubernetes_cluster.main.id
  data_collection_rule_id = azurerm_monitor_data_collection_rule.container_insights.id
  description             = "Container Insights of the sample: removing it stops the collection for this cluster."
}
