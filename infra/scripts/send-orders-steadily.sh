#!/usr/bin/env bash
# Sends one order a second to orders-api for N seconds from a pod in the cluster, through the app's Service, the way
# a real caller does (task 4.3 of m2-manage-function-apps: restart under load). A port-forward would pin one pod and
# break when the restart replaces it. Prints the count per HTTP status; failures with their time.
#
# Run where kubectl reaches the cluster (the jumpbox). Usage: infra/scripts/send-orders-steadily.sh start [seconds]
#                                                          infra/scripts/send-orders-steadily.sh report
set -euo pipefail

pod_name=order-load
read -r -d '' load_client <<'EOF' || true
import datetime, json, sys, time, urllib.error, urllib.request
end = time.time() + int(sys.argv[1])
order = {"customer": "Contoso Bikes", "lines": [{"sku": "HELMET-01", "quantity": 1, "unit_price": "49.90"}]}
body = json.dumps(order).encode()
while time.time() < end:
    started = time.time()
    request = urllib.request.Request("http://orders-api.orders.svc/api/orders", data=body,
                                     headers={"Content-Type": "application/json"})
    try:
        status = urllib.request.urlopen(request, timeout=5).status
    except urllib.error.HTTPError as error:
        status = error.code
    except Exception as error:
        status = type(error).__name__
    print(datetime.datetime.now(datetime.UTC).strftime("%H:%M:%S"), status, flush=True)
    time.sleep(max(0, 1 - (time.time() - started)))
EOF

case "${1:-}" in
  start)
    # The app's own image has Python; no other image to pull into the private cluster.
    image=$(kubectl -n orders get deployment orders-api -o jsonpath='{.spec.template.spec.containers[0].image}')
    kubectl -n orders delete pod "$pod_name" --ignore-not-found
    kubectl -n orders run "$pod_name" --image="$image" --restart=Never --command -- \
      python3 -c "$load_client" "${2:-900}"
    ;;
  report)
    kubectl -n orders logs "$pod_name" | awk '{print $2}' | sort | uniq -c
    echo "== Failures"
    kubectl -n orders logs "$pod_name" | grep -v ' 201$' || echo "none"
    ;;
  *)
    echo "Usage: $0 start [seconds] | report" >&2
    exit 1
    ;;
esac
