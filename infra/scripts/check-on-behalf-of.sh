#!/usr/bin/env bash
# Checks the console's identity model end to end (ADR-0002, docs/verification.md V4): in a pod running as the console's
# service account, exchange the signed-in user's token on their behalf for one accepted by the AKS API server, using
# the federated credential of the service account (no secret), then list pods with it.
#
# Needs: az signed in as the user, kubectl, kubelogin, CONSOLE_TRUSTS_AZURE_CLI=true in the azd environment (so that
# the Azure CLI can request the console's scope). Usage: infra/scripts/check-on-behalf-of.sh
set -euo pipefail

azd_value() { azd env get-value "$1"; }

tenant_id=$(azd_value AZURE_TENANT_ID)
client_id=$(azd_value CONSOLE_CLIENT_ID)
resource_group=$(azd_value AZURE_RESOURCE_GROUP)
cluster_name=$(azd_value AZURE_AKS_CLUSTER_NAME)
namespace=$(azd_value CONSOLE_NAMESPACE)
service_account=$(azd_value CONSOLE_SERVICE_ACCOUNT)
pod_name=check-on-behalf-of

kubeconfig=$(mktemp)
trap 'kubectl --kubeconfig "$kubeconfig" -n "$namespace" delete pod "$pod_name" --ignore-not-found --wait=false >/dev/null; rm -f "$kubeconfig"' EXIT
az aks get-credentials -g "$resource_group" -n "$cluster_name" --file "$kubeconfig" --only-show-errors
kubelogin convert-kubeconfig -l azurecli --kubeconfig "$kubeconfig"
kube() { kubectl --kubeconfig "$kubeconfig" "$@"; }

echo "== Service account $namespace/$service_account, trusted by the console's app registration"
kube apply -f - <<EOF
apiVersion: v1
kind: Namespace
metadata:
  name: $namespace
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: $service_account
  namespace: $namespace
  annotations:
    azure.workload.identity/client-id: "$client_id"
    azure.workload.identity/tenant-id: "$tenant_id"
---
apiVersion: v1
kind: Pod
metadata:
  name: $pod_name
  namespace: $namespace
  labels:
    azure.workload.identity/use: "true"
spec:
  serviceAccountName: $service_account
  restartPolicy: Never
  containers:
    - name: check
      image: mcr.microsoft.com/azurelinux/base/python:3.12
      command: ["sleep", "600"]
EOF
kube -n "$namespace" wait --for=condition=Ready "pod/$pod_name" --timeout=180s

echo "== The user's token for the console (what the browser session holds)"
user_token=$(az account get-access-token --scope "api://$client_id/access_as_user" --query accessToken -o tsv)
user_name=$(az ad signed-in-user show --query userPrincipalName -o tsv)

echo "== In the pod: on-behalf-of exchange, then the Kubernetes API as the user"
# The token and the expected user name go through stdin, never through arguments or files.
check_script=$(cat "$(dirname "$0")/check_on_behalf_of.py")
printf '%s\n%s' "$user_token" "$user_name" | kube -n "$namespace" exec -i "$pod_name" -- python3 -c "$check_script"
