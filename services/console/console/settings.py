"""The console's settings, read once from the environment (the Kubernetes manifest, or .env for a local run)."""

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

AKS_API_SCOPE = "6dae42f8-4368-4678-94ff-3960e28e3630/.default"  # Azure Kubernetes Service AAD Server
IN_CLUSTER_CA_FILE = Path("/var/run/secrets/kubernetes.io/serviceaccount/ca.crt")


@dataclass(frozen=True)
class Settings:
    tenant_id: str
    client_id: str
    authority_host: str
    federated_token_file: str
    public_url: str
    api_server_url: str
    api_server_ca_file: str
    app_namespaces: tuple[str, ...]
    session_hours: int
    # A link template with {namespace} and {app}; empty means no link (design D5 of m4-observe-function-apps).
    observability_url: str = ""
    # Shown in the top app bar so that a user with several consoles knows which cluster this is; empty shows none.
    cluster_name: str = ""

    @property
    def authority(self) -> str:
        return f"{self.authority_host.rstrip('/')}/{self.tenant_id}"

    @property
    def console_scope(self) -> str:
        """The scope the browser session's token is issued for: the console's own API (ADR-0002)."""
        return f"api://{self.client_id}/access_as_user"

    @property
    def redirect_uri(self) -> str:
        return f"{self.public_url.rstrip('/')}/auth/callback"

    @property
    def is_https(self) -> bool:
        return self.public_url.startswith("https://")


def load_settings() -> Settings:
    # AZURE_* values are injected by the Workload Identity webhook in the cluster.
    return Settings(
        tenant_id=os.environ["AZURE_TENANT_ID"],
        client_id=os.environ["AZURE_CLIENT_ID"],
        authority_host=os.environ.get("AZURE_AUTHORITY_HOST", "https://login.microsoftonline.com/"),
        federated_token_file=os.environ.get("AZURE_FEDERATED_TOKEN_FILE", ""),
        public_url=os.environ["CONSOLE_PUBLIC_URL"],
        api_server_url=os.environ.get("KUBERNETES_API_SERVER_URL", "https://kubernetes.default.svc"),
        api_server_ca_file=str(IN_CLUSTER_CA_FILE) if IN_CLUSTER_CA_FILE.exists() else "",
        app_namespaces=parse_namespaces(os.environ.get("CONSOLE_APP_NAMESPACES", "")),
        session_hours=int(os.environ.get("CONSOLE_SESSION_HOURS", "8")),
        observability_url=os.environ.get("CONSOLE_OBSERVABILITY_URL", ""),
        cluster_name=os.environ.get("CONSOLE_CLUSTER_NAME", ""),
    )


def observability_link(url_template: str, namespace: str, app: str) -> str:
    """The team's observability view for one app, or "" when none is configured."""
    if not url_template:
        return ""
    encoded_namespace = quote(namespace, safe="")
    encoded_app = quote(app, safe="")
    return url_template.replace("{namespace}", encoded_namespace).replace("{app}", encoded_app)


def parse_namespaces(value: str) -> tuple[str, ...]:
    """Comma-separated namespaces the console tries when the user cannot list the whole cluster."""
    return tuple(name.strip() for name in value.split(",") if name.strip())
