# The three roles of the console (ADR-0002, ADR-0007), assignable on the cluster or one of its namespaces
# (<cluster id>/namespaces/<name>). The built-in AKS roles do not fit: Reader cannot read KEDA objects, Writer reads
# Secrets (docs/verification.md, V3). Azure has no data action per custom resource kind: KEDA's ScaledObjects are covered
# by the generic customresources actions, which an ABAC condition on the assignment can narrow (preview, V5).

locals {
  console_reader_data_actions = [
    "Microsoft.ContainerService/managedClusters/namespaces/read",
    "Microsoft.ContainerService/managedClusters/apps/deployments/read",
    "Microsoft.ContainerService/managedClusters/apps/replicasets/read",
    "Microsoft.ContainerService/managedClusters/pods/read",
    "Microsoft.ContainerService/managedClusters/events/read",
    "Microsoft.ContainerService/managedClusters/events.k8s.io/events/read",
    "Microsoft.ContainerService/managedClusters/configmaps/read",
    "Microsoft.ContainerService/managedClusters/metrics.k8s.io/pods/read",
    # KEDA's HorizontalPodAutoscaler holds the trigger's current value, e.g. the queue length (D16).
    "Microsoft.ContainerService/managedClusters/autoscaling/horizontalpodautoscalers/read",
    "Microsoft.ContainerService/managedClusters/customresources/read",
  ]
  console_operator_extra_data_actions = [
    "Microsoft.ContainerService/managedClusters/apps/deployments/write",
    "Microsoft.ContainerService/managedClusters/configmaps/write",
    "Microsoft.ContainerService/managedClusters/customresources/write",
  ]
  # Exec reaches every file, process and Secret value of the instance, so it has its own role (ADR-0007).
  console_debugger_extra_data_actions = [
    "Microsoft.ContainerService/managedClusters/pods/exec/action",
  ]
}

resource "azurerm_role_definition" "console_reader" {
  name        = "Functions console reader (${var.environment_name})"
  scope       = azurerm_resource_group.main.id
  description = "Read the Function apps of an AKS cluster through the Functions on AKS console: no Secrets, no changes."

  permissions {
    actions      = ["Microsoft.ContainerService/managedClusters/read"]
    data_actions = local.console_reader_data_actions
  }

  assignable_scopes = [azurerm_resource_group.main.id]
}

resource "azurerm_role_definition" "console_operator" {
  name        = "Functions console operator (${var.environment_name})"
  scope       = azurerm_resource_group.main.id
  description = "Read, restart, scale and configure the Function apps of an AKS cluster through the Functions on AKS console: no Secrets, no shell."

  permissions {
    actions      = ["Microsoft.ContainerService/managedClusters/read"]
    data_actions = concat(local.console_reader_data_actions, local.console_operator_extra_data_actions)
  }

  assignable_scopes = [azurerm_resource_group.main.id]
}

resource "azurerm_role_definition" "console_debugger" {
  name        = "Functions console debugger (${var.environment_name})"
  scope       = azurerm_resource_group.main.id
  description = "Read the Function apps of an AKS cluster and run commands, browse files and see processes in their instances through the Functions on AKS console."

  permissions {
    actions      = ["Microsoft.ContainerService/managedClusters/read"]
    data_actions = concat(local.console_reader_data_actions, local.console_debugger_extra_data_actions)
  }

  assignable_scopes = [azurerm_resource_group.main.id]
}

output "CONSOLE_READER_ROLE_ID" { value = azurerm_role_definition.console_reader.role_definition_resource_id }
output "CONSOLE_OPERATOR_ROLE_ID" { value = azurerm_role_definition.console_operator.role_definition_resource_id }
output "CONSOLE_DEBUGGER_ROLE_ID" { value = azurerm_role_definition.console_debugger.role_definition_resource_id }
