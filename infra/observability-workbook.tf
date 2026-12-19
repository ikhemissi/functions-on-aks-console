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

  # A table of days, shown as is and joined by the workbook's merge step with each app's share of the day (design D3):
  # usage_day is the merge key.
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
    queries                 = local.workbook_queries
  })
}

locals {
  # The console replaces {namespace} and {app} (design D5), so they stay literal in the encoded parameters.
  workbook_parameters = replace(replace(
    urlencode(jsonencode({ Namespace = "{namespace}", App = "{app}" })),
  "%7Bnamespace%7D", "{namespace}"), "%7Bapp%7D", "{app}")
}

# Opens the workbook on the console's app through the portal's NotebookParams input, which Microsoft Learn did not
# document on 2026-12-19 (D54); without it, or if the portal ignores it, the workbook opens on its first app.
output "OBSERVABILITY_WORKBOOK_URL" {
  value = join("/", [
    "https://portal.azure.com/#blade/AppInsightsExtension/WorkbookViewerBlade",
    "ComponentId", urlencode(lower(module.monitoring.log_analytics_workspace_id)),
    "ConfigurationId", urlencode(azurerm_application_insights_workbook.function_apps.id),
    "NotebookParams", local.workbook_parameters,
  ])
}
