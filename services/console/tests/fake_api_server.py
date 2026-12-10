"""A fake Kubernetes API server on a local port: answers each path with a configured status and body, filters list items
by label selector as the API server does, and records the requests, so that tests run the real Kubernetes client without
a cluster."""

import json
import threading
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


class FakeApiServer:
    def __init__(self) -> None:
        self.responses: dict[str, tuple[int, dict]] = {}
        self.requests: list[dict] = []
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler_class())

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def respond(self, path: str, status: int, body: dict) -> None:
        self.responses[path] = (status, body)

    def start(self) -> None:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def stop(self) -> None:
        self._server.shutdown()

    def _handler_class(self) -> type[BaseHTTPRequestHandler]:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                url = urlparse(self.path)
                fake.requests.append(
                    {"path": url.path, "query": url.query, "authorization": self.headers["Authorization"]}
                )
                status, body = fake.responses.get(url.path, forbidden())
                selector = parse_qs(url.query).get("labelSelector", [""])[0]
                payload = json.dumps(filter_by_label_selector(body, selector)).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args) -> None:
                pass

        return Handler


def filter_by_label_selector(body: dict, selector: str) -> dict:
    """Keeps the list items matching every term of the selector: `key` (the label exists) or `key=value`."""
    if "items" not in body or not selector:
        return body
    items = [item for item in body["items"] if matches_selector(item["metadata"].get("labels") or {}, selector)]
    return {**body, "items": items}


def matches_selector(labels: dict[str, str], selector: str) -> bool:
    for term in selector.split(","):
        key, has_value, value = term.partition("=")
        if key not in labels:
            return False
        if has_value and labels[key] != value:
            return False
    return True


def forbidden() -> tuple[int, dict]:
    return 403, {"kind": "Status", "apiVersion": "v1", "status": "Failure", "reason": "Forbidden", "code": 403}


def not_found() -> dict:
    return {"kind": "Status", "apiVersion": "v1", "status": "Failure", "reason": "NotFound", "code": 404}


def deployment(
    namespace: str,
    name: str,
    desired: int = 1,
    ready: int | None = None,
    image: str | None = None,
    is_labelled: bool = True,
    env: list[dict] | None = None,
    env_from: list[dict] | None = None,
) -> dict:
    """A Deployment as the API server returns it for a sample app, with the fields the client requires."""
    selector_labels = {"app": name}
    labels = {"functions-console/app": name} if is_labelled else {"app": name}
    container = {
        "name": name,
        "image": image or f"registry.example/{name}:1",
        "env": env or [],
        "envFrom": env_from or [],
    }
    ready_count = desired if ready is None else ready
    return {
        "metadata": {"name": name, "namespace": namespace, "labels": labels},
        "spec": {
            "replicas": desired,
            "selector": {"matchLabels": selector_labels},
            "template": {"metadata": {"labels": selector_labels}, "spec": {"containers": [container]}},
        },
        "status": {"replicas": desired, "readyReplicas": ready_count},
    }


def deployment_list(*apps: tuple[str, str]) -> dict:
    items = [deployment(namespace, name) for namespace, name in apps]
    return object_list("DeploymentList", "apps/v1", items)


def object_list(kind: str, api_version: str, items: list[dict]) -> dict:
    return {"kind": kind, "apiVersion": api_version, "metadata": {}, "items": items}


def pod(
    namespace: str,
    app: str,
    name: str,
    is_ready: bool = True,
    waiting_reason: str | None = None,
    restarts: int = 0,
    node: str = "aks-system-0",
    age: timedelta = timedelta(minutes=30),
) -> dict:
    """A Pod of a sample app, with the container status fields the client requires."""
    created = (datetime.now(UTC) - age).strftime("%Y-%m-%dT%H:%M:%SZ")
    state = {"waiting": {"reason": waiting_reason}} if waiting_reason else {"running": {"startedAt": created}}
    container_status = {
        "name": app,
        "image": f"registry.example/{app}:1",
        "imageID": "",
        "ready": is_ready,
        "restartCount": restarts,
        "state": state,
    }
    return {
        "metadata": {"name": name, "namespace": namespace, "labels": {"app": app}, "creationTimestamp": created},
        "spec": {"nodeName": node, "containers": [{"name": app, "image": f"registry.example/{app}:1"}]},
        "status": {
            "phase": "Running" if is_ready else "Pending",
            "conditions": [{"type": "Ready", "status": "True" if is_ready else "False"}],
            "containerStatuses": [container_status],
        },
    }


def pod_list(*pods: dict) -> dict:
    return object_list("PodList", "v1", list(pods))


def scaled_object(namespace: str, app: str, trigger_type: str = "azure-queue", minimum=0, maximum=10) -> dict:
    """A KEDA ScaledObject, as the custom objects API returns it (a plain dictionary)."""
    return {
        "apiVersion": "keda.sh/v1alpha1",
        "kind": "ScaledObject",
        "metadata": {"name": app, "namespace": namespace},
        "spec": {
            "scaleTargetRef": {"name": app},
            "minReplicaCount": minimum,
            "maxReplicaCount": maximum,
            "triggers": [{"type": trigger_type, "metadata": {"queueName": "invoices"}}],
        },
    }


def scaled_object_list(*scaled_objects: dict) -> dict:
    return object_list("ScaledObjectList", "keda.sh/v1alpha1", list(scaled_objects))


def config_map(namespace: str, name: str, data: dict[str, str]) -> dict:
    return {"kind": "ConfigMap", "apiVersion": "v1", "metadata": {"name": name, "namespace": namespace}, "data": data}
