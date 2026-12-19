"""A fake Kubernetes API server on a local port: answers each path with a configured status and body, filters list items
by label selector as the API server does, and records the requests, so that tests run the real Kubernetes client without
a cluster. Pod logs are plain text; a `follow` request stays open, as on a real API server, until the client leaves.
Writes (POST, PATCH, PUT) are recorded with their body and answered with the configured object; access reviews are
answered from the denied (verb, resource, namespace) triples, a subresource written `pods/exec`, everything else allowed."""

import json
import select
import socket
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

LOG_TIME = "2026-12-10T07:00:00.000000000Z"
ACCESS_REVIEWS_PATH = "/apis/authorization.k8s.io/v1/selfsubjectaccessreviews"
FOLLOW_LIMIT_SECONDS = 30


@dataclass
class InstanceLog:
    lines: list[str]
    previous_lines: list[str] | None = None


class FakeApiServer:
    def __init__(self) -> None:
        self.responses: dict[str, tuple[int, dict]] = {}
        self.requests: list[dict] = []
        self.logs: dict[str, InstanceLog] = {}
        self.open_log_streams = 0
        self.writes: list[dict] = []
        self.denied_actions: set[tuple[str, str, str]] = set()
        self.is_access_review_refused = False
        self.refused_write_paths: set[str] = set()
        self._lock = threading.Lock()
        self._stopping = threading.Event()
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler_class())

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def respond(self, path: str, status: int, body: dict) -> None:
        self.responses[path] = (status, body)

    def serve_log(self, namespace: str, pod: str, lines: list[str], previous_lines: list[str] | None = None) -> None:
        """The log of an instance's container, and of its container before the latest restart (None: no restart)."""
        self.logs[log_path(namespace, pod)] = InstanceLog(lines, previous_lines)

    def deny(self, verb: str, resource: str, namespace: str) -> None:
        """Access reviews for this action answer `allowed: false`, as the API server does for a missing role."""
        self.denied_actions.add((verb, resource, namespace))

    def refuse_writes_to(self, path: str) -> None:
        """Writes to this path get 403, as for a role without write rights; reads still work."""
        self.refused_write_paths.add(path)

    def writes_to(self, path: str) -> list[dict]:
        return [write for write in self.writes if write["path"] == path]

    def log_requests(self) -> list[dict]:
        return [request for request in self.requests if request["path"].endswith("/log")]

    def wait_until_no_log_stream_is_open(self, timeout_seconds: float) -> bool:
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if self.open_log_streams == 0:
                return True
            time.sleep(0.05)
        return False

    def start(self) -> None:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def stop(self) -> None:
        self._stopping.set()
        self._server.shutdown()

    def _handler_class(self) -> type[BaseHTTPRequestHandler]:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            # Chunked responses, which a followed log needs, exist from HTTP/1.1 on.
            protocol_version = "HTTP/1.1"

            def do_GET(self) -> None:
                url = urlparse(self.path)
                fake.requests.append(
                    {"path": url.path, "query": url.query, "authorization": self.headers["Authorization"]}
                )
                if url.path in fake.logs:
                    self.write_log(fake.logs[url.path], parse_qs(url.query))
                    return
                status, body = fake.responses.get(url.path, forbidden())
                selector = parse_qs(url.query).get("labelSelector", [""])[0]
                self.write_json(status, filter_by_label_selector(body, selector))

            def do_POST(self) -> None:
                self.record_write()

            def do_PATCH(self) -> None:
                self.record_write()

            def do_PUT(self) -> None:
                self.record_write()

            def record_write(self) -> None:
                url = urlparse(self.path)
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                write = {
                    "method": self.command,
                    "path": url.path,
                    "body": body,
                    "authorization": self.headers["Authorization"],
                    "content_type": self.headers.get("Content-Type", ""),
                }
                if url.path == ACCESS_REVIEWS_PATH:
                    self.answer_access_review(body)
                    return
                fake.writes.append(write)
                if url.path in fake.refused_write_paths:
                    self.write_json(*forbidden())
                    return
                status, stored = fake.responses.get(url.path, (200, None))
                if status >= 400:
                    self.write_json(status, stored or forbidden()[1])
                    return
                # Created or replaced objects come back as sent; patched ones as configured, the patch not merged.
                self.write_json(200, stored if self.command == "PATCH" and stored else body)

            def answer_access_review(self, review: dict) -> None:
                if fake.is_access_review_refused:
                    self.write_json(*forbidden())
                    return
                attributes = review["spec"]["resourceAttributes"]
                resource = attributes["resource"]
                if attributes.get("subresource"):
                    resource = f"{resource}/{attributes['subresource']}"
                action = (attributes["verb"], resource, attributes.get("namespace", ""))
                is_allowed = action not in fake.denied_actions
                answer = {**review, "status": {"allowed": is_allowed, "reason": "" if is_allowed else "denied"}}
                fake.writes.append(
                    {
                        "method": "POST",
                        "path": ACCESS_REVIEWS_PATH,
                        "body": review,
                        "authorization": self.headers["Authorization"],
                        "content_type": "",
                    }
                )
                self.write_json(201, answer)

            def write_log(self, instance_log: InstanceLog, query: dict[str, list[str]]) -> None:
                is_previous = query.get("previous") == ["true"]
                lines = instance_log.previous_lines if is_previous else instance_log.lines
                if lines is None:
                    self.write_json(400, previous_container_not_found())
                    return
                tail_lines = int(query.get("tailLines", ["0"])[0])
                if tail_lines:
                    lines = lines[-tail_lines:]
                if query.get("timestamps") == ["true"]:
                    lines = [f"{LOG_TIME} {line}" for line in lines]
                text = "".join(f"{line}\n" for line in lines).encode()
                if query.get("follow") == ["true"]:
                    self.follow_log(text)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(text)))
                self.end_headers()
                self.wfile.write(text)

            def follow_log(self, text: bytes) -> None:
                """Writes the lines, then holds the response open until the client closes it, as `follow` does."""
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                if text:
                    self.wfile.write(f"{len(text):x}\r\n".encode() + text + b"\r\n")
                self.wfile.flush()
                self.close_connection = True
                with fake._lock:
                    fake.open_log_streams += 1
                try:
                    self.hold_until_client_leaves()
                finally:
                    with fake._lock:
                        fake.open_log_streams -= 1

            def hold_until_client_leaves(self) -> None:
                deadline = time.monotonic() + FOLLOW_LIMIT_SECONDS
                while not fake._stopping.is_set() and time.monotonic() < deadline:
                    if self.has_client_left():
                        return

            def has_client_left(self) -> bool:
                is_readable, _, _ = select.select([self.connection], [], [], 0.05)
                if not is_readable:
                    return False
                try:
                    return self.connection.recv(1, socket.MSG_PEEK) == b""
                except OSError:
                    return True

            def write_json(self, status: int, body: dict) -> None:
                payload = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args) -> None:
                pass

        return Handler


def log_path(namespace: str, pod: str) -> str:
    return f"/api/v1/namespaces/{namespace}/pods/{pod}/log"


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


def previous_container_not_found() -> dict:
    return {"kind": "Status", "apiVersion": "v1", "status": "Failure", "reason": "BadRequest", "code": 400}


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
    revision: int | None = None,
    annotations: dict[str, str] | None = None,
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
        "metadata": {
            "name": name,
            "namespace": namespace,
            "labels": labels,
            "annotations": ({"deployment.kubernetes.io/revision": str(revision)} if revision else {})
            | (annotations or {}),
        },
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
    node: str | None = "aks-system-0",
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


def replica_set(namespace: str, app: str, revision: int, image: str, created: str) -> dict:
    """A ReplicaSet of a Deployment's revision, as the API server keeps them for the history."""
    labels = {"app": app}
    return {
        "metadata": {
            "name": f"{app}-{revision}",
            "namespace": namespace,
            "labels": labels,
            "creationTimestamp": created,
            "annotations": {"deployment.kubernetes.io/revision": str(revision)},
            "ownerReferences": [{"apiVersion": "apps/v1", "kind": "Deployment", "name": app, "uid": f"uid-{app}"}],
        },
        "spec": {
            "selector": {"matchLabels": labels},
            "template": {"metadata": {"labels": labels}, "spec": {"containers": [{"name": app, "image": image}]}},
        },
    }


def replica_set_list(*replica_sets: dict) -> dict:
    return object_list("ReplicaSetList", "apps/v1", list(replica_sets))
