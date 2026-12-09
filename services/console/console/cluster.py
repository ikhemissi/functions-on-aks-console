"""The console's access to the cluster, always as the signed-in user (ADR-0002): one Kubernetes client per request,
built from the user's AKS token, and the few reads the pages need. A Function app is a Deployment labelled
functions-console/app (ADR-0003). The console never reads a Secret: the console's roles grant no access to Secrets.

A user whose role covers some namespaces only cannot list Deployments cluster-wide, and the console has no rights of
its own to find their namespaces: it then tries the namespaces the platform operator configured (CONSOLE_APP_NAMESPACES,
decision D13). Every other read is made in one namespace, so it needs no such fallback.
"""

from kubernetes import client as kubernetes

from console.settings import Settings

APP_LABEL = "functions-console/app"
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
KEDA_GROUP = "keda.sh"
KEDA_VERSION = "v1alpha1"
KEDA_SCALED_OBJECTS = "scaledobjects"


class NoAccessError(Exception):
    """The user may see no Function app on this cluster, or not this one (P001-C01-AC3)."""


class AppNotFoundError(Exception):
    """No Deployment of that name carries the Function app label in that namespace."""


def api_client_for(settings: Settings, aks_token: str) -> kubernetes.ApiClient:
    configuration = kubernetes.Configuration()
    configuration.host = settings.api_server_url
    configuration.api_key = {"authorization": f"Bearer {aks_token}"}
    configuration.ssl_ca_cert = settings.api_server_ca_file or None
    return kubernetes.ApiClient(configuration)


def list_labelled_deployments(api_client: kubernetes.ApiClient, namespaces: tuple[str, ...]) -> list:
    apps_api = kubernetes.AppsV1Api(api_client)
    try:
        return apps_api.list_deployment_for_all_namespaces(label_selector=APP_LABEL).items
    except kubernetes.ApiException as error:
        if error.status != HTTP_FORBIDDEN:
            raise
    return list_in_configured_namespaces(apps_api, namespaces)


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


def read_labelled_deployment(api_client: kubernetes.ApiClient, namespace: str, name: str):
    try:
        deployment = kubernetes.AppsV1Api(api_client).read_namespaced_deployment(name, namespace)
    except kubernetes.ApiException as error:
        if error.status == HTTP_FORBIDDEN:
            raise NoAccessError from error
        if error.status == HTTP_NOT_FOUND:
            raise AppNotFoundError from error
        raise
    if APP_LABEL not in (deployment.metadata.labels or {}):
        raise AppNotFoundError
    return deployment


def list_instances(api_client: kubernetes.ApiClient, deployment) -> list:
    """The Pods of a Deployment, found by its selector's labels (the sample apps and `func kubernetes deploy` use
    matchLabels only)."""
    match_labels = deployment.spec.selector.match_labels or {}
    selector = ",".join(f"{key}={value}" for key, value in sorted(match_labels.items()))
    core_api = kubernetes.CoreV1Api(api_client)
    return core_api.list_namespaced_pod(deployment.metadata.namespace, label_selector=selector).items


def list_scaled_objects(api_client: kubernetes.ApiClient, namespace: str) -> list[dict]:
    custom_api = kubernetes.CustomObjectsApi(api_client)
    try:
        response = custom_api.list_namespaced_custom_object(KEDA_GROUP, KEDA_VERSION, namespace, KEDA_SCALED_OBJECTS)
    except kubernetes.ApiException as error:
        # 404: KEDA is not installed; 403: the user's role does not cover custom resources. The page then shows the
        # apps without their scaler rather than an error.
        if error.status in (HTTP_FORBIDDEN, HTTP_NOT_FOUND):
            return []
        raise
    return response.get("items", [])


def read_config_map_data(api_client: kubernetes.ApiClient, namespace: str, name: str) -> dict[str, str] | None:
    """The config map's values, or None when the user may not read it or it does not exist."""
    try:
        config_map = kubernetes.CoreV1Api(api_client).read_namespaced_config_map(name, namespace)
    except kubernetes.ApiException as error:
        if error.status in (HTTP_FORBIDDEN, HTTP_NOT_FOUND):
            return None
        raise
    return config_map.data or {}
