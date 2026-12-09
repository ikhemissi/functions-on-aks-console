"""The console's view of the cluster, always as the signed-in user (ADR-0002): one Kubernetes client per request, built
from the user's AKS token. A Function app is a Deployment labelled functions-console/app (ADR-0003).

A user whose role covers some namespaces only cannot list Deployments cluster-wide, and the console has no rights of
its own to find their namespaces: it then tries the namespaces the platform operator configured (CONSOLE_APP_NAMESPACES).
"""

from dataclasses import dataclass

from kubernetes import client as kubernetes

from console.settings import Settings

APP_LABEL = "functions-console/app"
HTTP_FORBIDDEN = 403


class NoAccessError(Exception):
    """The user may see no Function app on this cluster (P001-C01-AC3)."""


@dataclass(frozen=True)
class FunctionAppSummary:
    name: str
    namespace: str


def api_client_for(settings: Settings, aks_token: str) -> kubernetes.ApiClient:
    configuration = kubernetes.Configuration()
    configuration.host = settings.api_server_url
    configuration.api_key = {"authorization": f"Bearer {aks_token}"}
    configuration.ssl_ca_cert = settings.api_server_ca_file or None
    return kubernetes.ApiClient(configuration)


def list_function_apps(settings: Settings, aks_token: str) -> list[FunctionAppSummary]:
    with api_client_for(settings, aks_token) as api_client:
        apps_api = kubernetes.AppsV1Api(api_client)
        try:
            deployments = apps_api.list_deployment_for_all_namespaces(label_selector=APP_LABEL).items
        except kubernetes.ApiException as error:
            if error.status != HTTP_FORBIDDEN:
                raise
            deployments = list_in_configured_namespaces(apps_api, settings.app_namespaces)
    return sorted(
        (FunctionAppSummary(name=item.metadata.name, namespace=item.metadata.namespace) for item in deployments),
        key=lambda app: (app.namespace, app.name),
    )


def list_in_configured_namespaces(apps_api: kubernetes.AppsV1Api, namespaces: tuple[str, ...]) -> list:
    deployments = []
    readable_namespace_count = 0
    for namespace in namespaces:
        try:
            deployments += apps_api.list_namespaced_deployment(namespace, label_selector=APP_LABEL).items
        except kubernetes.ApiException as error:
            if error.status != HTTP_FORBIDDEN:
                raise
            continue
        readable_namespace_count += 1
    if readable_namespace_count == 0:
        raise NoAccessError
    return deployments
