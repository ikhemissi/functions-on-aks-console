# The function apps workbook (P004-C01 to C03, design D4): for a chosen app, its usage, its errors and the cost per app,
# from the Log Analytics workspace (Application Insights and Container Insights tables) and Cost Management. Its JSON
# is the template infra/workbooks/function-apps.json; the KQL of each view is a file in infra/workbooks/queries/.
# Viewers read with their own rights: Log Analytics Reader on the workspace, Cost Management Reader for the cost.

locals {
  workbook_queries = {
    for query_file in fileset("${path.module}/workbooks/queries", "*.kql") :
    trimsuffix(query_file, ".kql") => file("${path.module}/workbooks/queries/${query_file}")
  }

  # The cluster's daily cost, from the Cost Management query API called with the viewer's rights through the
  # workbook's Azure Resource Manager data source (design D6): the cluster resource and its node resource group.
  # Without grouping, each row is [cost, yyyyMMdd, currency]. PreTaxCost follows the API's documented example
  # (https://learn.microsoft.com/rest/api/cost-management/query/usage).
  cluster_cost_request = {
    version = "ARMEndpoint/1.0"
    method  = "POST"
    path    = "/subscriptions/${var.subscription_id}/providers/Microsoft.CostManagement/query"
    urlParams = [
      { key = "api-version", value = "2023-11-01" }
    ]
    headers       = []
    batchDisabled = false
    data = jsonencode({
      type      = "ActualCost"
      timeframe = "Custom"
      timePeriod = {
        from = "{TimeRange:startISO}"
        to   = "{TimeRange:endISO}"
      }
      dataset = {
        granularity = "Daily"
        aggregation = {
          totalCost = { name = "PreTaxCost", function = "Sum" }
        }
        filter = {
          or = [
            { dimensions = { name = "ResourceId", operator = "In", values = [lower(azurerm_kubernetes_cluster.main.id)] } },
            { dimensions = { name = "ResourceGroupName", operator = "In", values = [lower(azurerm_kubernetes_cluster.main.node_resource_group)] } },
          ]
        }
      }
    })
  }

  # Shown as a table of days.
  cluster_cost_query = jsonencode(merge(local.cluster_cost_request, {
    transformers = [{
      type = "jsonpath"
      settings = {
        tablePath = "$.properties.rows"
        columns = [
          { path = "$[1]", columnid = "usage_day" },
          { path = "$[0]", columnid = "cost" },
          { path = "$[2]", columnid = "currency" },
        ]
      }
    }]
  }))

  # All the rows in one value, for the ClusterDailyCost parameter that the cost per app query reads.
  cluster_cost_rows_query = jsonencode(merge(local.cluster_cost_request, {
    transformers = [{
      type = "jsonpath"
      settings = {
        tablePath = "$"
        columns   = [{ path = "$.properties.rows", columnid = "rows" }]
      }
    }]
  }))
}

resource "azurerm_application_insights_workbook" "function_apps" {
  # A workbook's name is a GUID; this one is stable for the resource group.
  name                = uuidv5("url", "${azurerm_resource_group.main.id}/workbooks/function-apps")
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  tags                = local.tags
  display_name        = "Function apps: usage, errors and cost (${var.environment_name})"
  # Listed with the workspace's workbooks.
  source_id = lower(module.monitoring.log_analytics_workspace_id)

  data_json = templatefile("${path.module}/workbooks/function-apps.json", {
    workspace_id            = module.monitoring.log_analytics_workspace_id
    application_insights_id = module.monitoring.application_insights_id
    cluster_id              = azurerm_kubernetes_cluster.main.id
    node_resource_group     = azurerm_kubernetes_cluster.main.node_resource_group
    cluster_cost_query      = local.cluster_cost_query
    cluster_cost_rows_query = local.cluster_cost_rows_query
    queries                 = local.workbook_queries
  })
}

# Opens the workbook on its first namespace and app; the user picks another in its parameters.
output "OBSERVABILITY_WORKBOOK_URL" {
  value = "https://portal.azure.com/#resource${azurerm_application_insights_workbook.function_apps.id}/workbook"
}
