#!/usr/bin/env bash
# Keeps the console open at http://localhost:<port> for a whole Bastion session: runs bastion-tunnel.sh and
# open-console.sh, restarts the console forward when its SSH connection drops (back in about 30 s), and restarts both every
# 50 minutes, before the tunnel's Entra SSH certificate (about an hour) expires.
# Stops when the session's Bastion host is gone. Ctrl+C closes everything.
#   infra/scripts/keep-console-open.sh
set -euo pipefail
scripts="$(dirname "${BASH_SOURCE[0]}")"
# shellcheck source=infra/scripts/bastion-settings.sh
source "$scripts/bastion-settings.sh"

renew_after_seconds=$((50 * 60))
children=()
stop_children() {
  for pid in "${children[@]}"; do kill "$pid" 2>/dev/null || true; done
  children=()
}
trap 'stop_children; exit 0' INT TERM

while az network bastion show -g "$RESOURCE_GROUP" -n "$BASTION_NAME" -o none 2>/dev/null; do
  step "Tunnel and console forward (renewed every $((renew_after_seconds / 60)) minutes)"
  "$scripts/bastion-tunnel.sh" >/dev/null 2>&1 &
  children+=("$!")
  sleep 30
  # A dropped forward comes back by itself instead of waiting for the next renewal.
  (
    trap 'kill "$forward" 2>/dev/null; exit 0' TERM
    while true; do
      "$scripts/open-console.sh" &
      forward=$!
      wait "$forward" || true
      sleep 5
    done
  ) &
  children+=("$!")
  sleep "$renew_after_seconds"
  stop_children
done
echo "The Bastion session has ended: start one with infra/scripts/bastion-up.sh."
