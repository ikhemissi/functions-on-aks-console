#!/usr/bin/env bash
# Creates the two fictional test users of P001-C01 (task 1.3 of m1-see-function-apps) and gives them a Temporary
# Access Pass to sign in with, so that no password is ever shown or kept:
#   - a reader, with the Functions console reader role on the "orders" namespace (P001-C01-AC2), and the operator and
#     debugger roles on the "invoices" namespace (milestones 2 and 3, D32, ADR-0007);
#   - a user with no role on the cluster (AC3).
# Their object IDs go to the azd environment; infra/hooks/predown/80-delete-test-users.sh deletes them.
# Needs: az signed in as a user who may create users and role assignments; for the passes, the Authentication
# Administrator Entra role active (activate it in Privileged Identity Management first, when it is eligible) and
# PowerShell 7 with the
# Microsoft.Graph.Authentication module (the Temporary Access Passes; device-code sign-in).
#   infra/scripts/create-test-users.sh
set -euo pipefail

environment_name=$(azd env get-value AZURE_ENV_NAME)
cluster_id=$(az aks show -g "$(azd env get-value AZURE_RESOURCE_GROUP)" -n "$(azd env get-value AZURE_AKS_CLUSTER_NAME)" --query id -o tsv)
reader_role_id=$(azd env get-value CONSOLE_READER_ROLE_ID)
domain=$(az rest --method get --url "https://graph.microsoft.com/v1.0/domains?\$select=id,isDefault" --query "value[?isDefault].id | [0]" -o tsv)

# create_user <short name> <display name>: prints the object ID; an existing user is reused.
create_user() {
  local user_principal_name="$1-$environment_name@$domain"
  local object_id
  object_id=$(az ad user show --id "$user_principal_name" --query id -o tsv 2>/dev/null || true)
  if [[ -z "$object_id" ]]; then
    # The password is never used (sign-in is with the Temporary Access Pass) and is not kept anywhere.
    object_id=$(az ad user create --display-name "$2 ($environment_name)" --user-principal-name "$user_principal_name" \
      --password "$(openssl rand -base64 30)Aa1!" --force-change-password-next-sign-in false --query id -o tsv)
  fi
  echo "$object_id"
}

echo "== Users"
reader_id=$(create_user console-reader "Functions console test reader")
no_role_id=$(create_user console-no-role "Functions console test user without role")
azd env set TEST_READER_OBJECT_ID "$reader_id"
azd env set TEST_NO_ROLE_OBJECT_ID "$no_role_id"

echo "== Reader role on the orders namespace, operator and debugger roles on the invoices namespace (D32)"
az role assignment create --assignee-object-id "$reader_id" --assignee-principal-type User \
  --role "$reader_role_id" --scope "$cluster_id/namespaces/orders" -o none
az role assignment create --assignee-object-id "$reader_id" --assignee-principal-type User \
  --role "$(azd env get-value CONSOLE_OPERATOR_ROLE_ID)" --scope "$cluster_id/namespaces/invoices" -o none
az role assignment create --assignee-object-id "$reader_id" --assignee-principal-type User \
  --role "$(azd env get-value CONSOLE_DEBUGGER_ROLE_ID)" --scope "$cluster_id/namespaces/invoices" -o none

echo "== Temporary Access Passes (sign in to Microsoft Graph when asked)"
pwsh -NoProfile -File "$(dirname "$0")/create-temporary-access-passes.ps1" \
  -UserIds "$reader_id,$no_role_id"
echo "Sign in at the console with $(az ad user show --id "$reader_id" --query userPrincipalName -o tsv) (reader)"
echo "and $(az ad user show --id "$no_role_id" --query userPrincipalName -o tsv) (no role)."
