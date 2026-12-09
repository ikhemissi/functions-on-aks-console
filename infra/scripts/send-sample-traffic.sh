#!/usr/bin/env bash
# Sends work to the sample apps (P001-C06-AC2, P001-C03-AC3): N orders to orders-api, each of which queues an invoice
# request for invoice-worker; with --malformed, also queues one message invoice-worker cannot invoice.
#
# Needs: az signed in as the deployer, kubectl, kubelogin, curl. Usage: infra/scripts/send-sample-traffic.sh [N] [--malformed]
set -euo pipefail

order_count=${1:-10}
is_malformed_requested=false
[[ "${2:-}" == "--malformed" ]] && is_malformed_requested=true

resource_group=$(azd env get-value AZURE_RESOURCE_GROUP)
cluster_name=$(azd env get-value AZURE_AKS_CLUSTER_NAME)
storage_account=$(azd env get-value SAMPLE_STORAGE_ACCOUNT)
local_port=18080

kubeconfig=$(mktemp)
port_forward_pid=""
cleanup() {
  [[ -n "$port_forward_pid" ]] && kill "$port_forward_pid" 2>/dev/null
  rm -f "$kubeconfig"
}
trap cleanup EXIT
az aks get-credentials -g "$resource_group" -n "$cluster_name" --file "$kubeconfig" --only-show-errors
kubelogin convert-kubeconfig -l azurecli --kubeconfig "$kubeconfig"

kubectl --kubeconfig "$kubeconfig" -n orders port-forward service/orders-api "$local_port:80" >/dev/null &
port_forward_pid=$!
for _ in $(seq 1 20); do
  curl -s -o /dev/null "http://localhost:$local_port/" && break
  sleep 1
done

echo "== $order_count orders to orders-api"
for number in $(seq 1 "$order_count"); do
  order="{\"customer\": \"Contoso Bikes\", \"lines\": [{\"sku\": \"HELMET-01\", \"quantity\": $number, \"unit_price\": \"49.90\"}]}"
  curl -s --fail-with-body -X POST "http://localhost:$local_port/api/orders" -H "Content-Type: application/json" -d "$order"
  echo
done

if [[ "$is_malformed_requested" == true ]]; then
  echo "== One malformed invoice request on the invoices queue"
  az storage message put --auth-mode login --account-name "$storage_account" --queue-name invoices \
    --content "this is not an invoice request" --only-show-errors --output none
fi
