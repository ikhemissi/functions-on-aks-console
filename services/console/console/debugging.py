"""Who may look inside an instance, and which instance (P003-C01-AC2, ADR-0007; design D8, D9 of
m3-debug-function-apps): the console, the file browser and the environment and process pages all run commands with
`pods/exec`, which only the debugger role grants; the instance must be one of the app's own."""

from console import cluster
from console.instances import Instance
from console.logs import InstanceNotFoundError, app_container_name
from console.permissions import is_allowed

DEBUGGER_ROLE_NEEDED = (
    "Opening a console, browsing files and seeing the environment or processes need the Functions console debugger "
    "role on this namespace."
)


def can_debug(api_client, namespace: str) -> bool:
    """A refused review answers yes: the exec itself is then refused by the API server if need be (design D8)."""
    return is_allowed(api_client, "create", "", "pods", namespace, subresource="exec")


def find_instance(api_client, namespace: str, app_name: str, pod_name: str) -> tuple[object, Instance]:
    """The app's Deployment and the named instance, in the app's first container (the Functions host)."""
    deployment = cluster.read_labelled_deployment(api_client, namespace, app_name)
    pod_names = {pod.metadata.name for pod in cluster.list_instances(api_client, deployment)}
    if pod_name not in pod_names:
        raise InstanceNotFoundError(pod_name)
    return deployment, Instance(namespace=namespace, pod=pod_name, container=app_container_name(deployment))
