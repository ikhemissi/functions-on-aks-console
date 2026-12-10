# The cluster's audit log in Log Analytics (P001-C01-AC4): it shows the person behind every call the console makes,
# since the console acts as the signed-in user (ADR-0002). The category is a setting (AKS_AUDIT_LOG_CATEGORY):
# kube-audit records every call, reads included (the console's milestone 1 pages only read); kube-audit-admin records
# only calls that change something and costs less (https://learn.microsoft.com/azure/aks/monitor-aks). Resource-specific
# tables (AKSAudit, AKSAuditAdmin) rather than AzureDiagnostics.

variable "aks_audit_log_category" {
  description = "Which AKS audit log goes to Log Analytics (AKS_AUDIT_LOG_CATEGORY): kube-audit (every call, reads included) or kube-audit-admin (changes only). Empty: kube-audit."
  type        = string
  default     = ""

  validation {
    condition     = contains(["", "kube-audit", "kube-audit-admin"], var.aks_audit_log_category)
    error_message = "aks_audit_log_category must be kube-audit or kube-audit-admin."
  }
}

locals {
  aks_audit_log_category = coalesce(var.aks_audit_log_category, "kube-audit")
}

resource "azurerm_monitor_diagnostic_setting" "aks_audit" {
  name                           = "aks-audit"
  target_resource_id             = azurerm_kubernetes_cluster.main.id
  log_analytics_workspace_id     = module.monitoring.log_analytics_workspace_id
  log_analytics_destination_type = "Dedicated"

  enabled_log {
    category = local.aks_audit_log_category
  }
}

output "AKS_AUDIT_LOG_CATEGORY_IN_USE" { value = local.aks_audit_log_category }
