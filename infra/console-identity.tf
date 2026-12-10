# The console's Entra identity (ADR-0002, design D6 of m1-see-function-apps): one app registration that signs users
# in, exposes the scope the browser session asks for, and exchanges the user's token on their behalf for one accepted
# by the AKS API server. The console's pod proves it is the app through a federated credential that trusts its
# Kubernetes service account directly: no client secret.

variable "console_local_port" {
  description = "Port on the operator's machine where infra/scripts/open-console.sh serves the console (CONSOLE_LOCAL_PORT). Empty: 8400."
  type        = string
  default     = ""
}

variable "console_trusts_azure_cli" {
  description = "Let the Azure CLI request tokens for the console's scope without a consent prompt, to test the on-behalf-of exchange from a terminal (CONSOLE_TRUSTS_AZURE_CLI). Default false."
  type        = bool
  default     = false
}

locals {
  # Private only (ADR-0005): the console is reached through a tunnel at http://localhost:<port>, the one http address
  # Entra accepts as a redirect URI.
  console_public_url      = "http://localhost:${coalesce(var.console_local_port, "8400")}"
  console_namespace       = "functions-console"
  console_service_account = "console"
  # Well-known application IDs.
  aks_aad_server_app_id = "6dae42f8-4368-4678-94ff-3960e28e3630" # Azure Kubernetes Service AAD Server
  azure_cli_app_id      = "04b07795-8ddb-461a-bbee-02f9e1bf7b46" # Microsoft Azure CLI
}

data "azuread_service_principal" "aks_aad_server" {
  client_id = local.aks_aad_server_app_id
}

resource "random_uuid" "console_access_scope" {}

resource "azuread_application" "console" {
  display_name     = "Functions on AKS console (${var.environment_name})"
  sign_in_audience = "AzureADMyOrg"
  owners           = [data.azurerm_client_config.current.object_id]

  api {
    requested_access_token_version = 2

    oauth2_permission_scope {
      id                         = random_uuid.console_access_scope.result
      value                      = "access_as_user"
      type                       = "User"
      enabled                    = true
      admin_consent_display_name = "Use the Functions on AKS console"
      admin_consent_description  = "Lets the console act on the AKS cluster as the signed-in user."
      user_consent_display_name  = "Use the Functions on AKS console"
      user_consent_description   = "Lets the console act on the AKS cluster as you."
    }
  }

  web {
    redirect_uris = ["${local.console_public_url}/auth/callback"]
  }

  required_resource_access {
    resource_app_id = local.aks_aad_server_app_id
    resource_access {
      id   = data.azuread_service_principal.aks_aad_server.oauth2_permission_scope_ids["user.read"]
      type = "Scope"
    }
  }

  # Owned by azuread_application_identifier_uri.console below.
  lifecycle {
    ignore_changes = [identifier_uris]
  }
}

# Set in a second step: an application cannot use its own client ID in its identifier URI at creation.
resource "azuread_application_identifier_uri" "console" {
  application_id = azuread_application.console.id
  identifier_uri = "api://${azuread_application.console.client_id}"
}

resource "azuread_service_principal" "console" {
  client_id = azuread_application.console.client_id
  owners    = [data.azurerm_client_config.current.object_id]
}

# Admin consent for the AKS API, so that the on-behalf-of exchange never needs a consent prompt.
resource "azuread_service_principal_delegated_permission_grant" "console_to_aks" {
  service_principal_object_id          = azuread_service_principal.console.object_id
  resource_service_principal_object_id = data.azuread_service_principal.aks_aad_server.object_id
  claim_values                         = ["user.read"]
}

resource "azuread_application_federated_identity_credential" "console_service_account" {
  application_id = azuread_application.console.id
  display_name   = "aks-${local.console_namespace}-${local.console_service_account}"
  audiences      = ["api://AzureADTokenExchange"]
  issuer         = azurerm_kubernetes_cluster.main.oidc_issuer_url
  subject        = "system:serviceaccount:${local.console_namespace}:${local.console_service_account}"
}

resource "azuread_application_pre_authorized" "azure_cli" {
  count                = var.console_trusts_azure_cli ? 1 : 0
  application_id       = azuread_application.console.id
  authorized_client_id = local.azure_cli_app_id
  permission_ids       = [random_uuid.console_access_scope.result]
}

output "CONSOLE_CLIENT_ID" { value = azuread_application.console.client_id }
output "CONSOLE_NAMESPACE" { value = local.console_namespace }
output "CONSOLE_SERVICE_ACCOUNT" { value = local.console_service_account }
output "CONSOLE_PUBLIC_URL" { value = local.console_public_url }
