#!/usr/bin/env bash
# Opens the private console in your browser's reach (ADR-0005): forwards http://localhost:<port> through the Bastion
# tunnel and the jumpbox to the internal load balancer of the add-on's NGINX. Needs a Bastion session
# (infra/scripts/bastion-up.sh) and, in another terminal, infra/scripts/bastion-tunnel.sh. Ctrl+C closes it.
#   infra/scripts/open-console.sh
set -euo pipefail
# shellcheck source=infra/scripts/bastion-settings.sh
source "$(dirname "${BASH_SOURCE[0]}")/bastion-settings.sh"

console_url="$(azd_value CONSOLE_PUBLIC_URL)"
local_port="${console_url##*:}"
ssh_config="$(dirname "${BASH_SOURCE[0]}")/../../.azure/$ENVIRONMENT_NAME/ssh/config"
[[ -f "$ssh_config" ]] || { echo "No SSH configuration: run infra/scripts/bastion-tunnel.sh first." >&2; exit 1; }

step "The NGINX internal address"
node_resource_group="$(az aks show -g "$RESOURCE_GROUP" -n "$(azd_value AZURE_AKS_CLUSTER_NAME)" --query nodeResourceGroup -o tsv)"
# The add-on's internal controller is the only internal load balancer frontend of the sample.
nginx_address="$(az network lb frontend-ip list -g "$node_resource_group" --lb-name kubernetes-internal \
  --query "[0].privateIPAddress" -o tsv)"
[[ -n "$nginx_address" ]] || { echo "No internal load balancer yet: is the console deployed?" >&2; exit 1; }

step "Console at $console_url (Ctrl+C to close)"
exec ssh -F "$ssh_config" -N -L "$local_port:$nginx_address:80" jumpbox
