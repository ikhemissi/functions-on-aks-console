"""A fake Kubernetes API server on a local port: answers each path with a configured status and body, and records the
requests, so that tests run the real Kubernetes client without a cluster."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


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
                payload = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args) -> None:
                pass

        return Handler


def forbidden() -> tuple[int, dict]:
    return 403, {"kind": "Status", "apiVersion": "v1", "status": "Failure", "reason": "Forbidden", "code": 403}


def deployment(namespace: str, name: str) -> dict:
    """A Deployment as the API server returns it for a sample app, with the fields the client requires."""
    labels = {"app": name}
    return {
        "metadata": {"name": name, "namespace": namespace, "labels": {"functions-console/app": name}},
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": labels},
            "template": {
                "metadata": {"labels": labels},
                "spec": {"containers": [{"name": name, "image": f"registry.example/{name}:1"}]},
            },
        },
        "status": {"replicas": 1, "readyReplicas": 1},
    }


def deployment_list(*apps: tuple[str, str]) -> dict:
    items = [deployment(namespace, name) for namespace, name in apps]
    return {"kind": "DeploymentList", "apiVersion": "apps/v1", "metadata": {}, "items": items}
