"""What the console shows of Function apps, read with the signed-in user's token: the app list with plain-word statuses
(P001-C02). The reads are in console.cluster, the rules in console.app_status."""

from datetime import UTC, datetime

from console import cluster
from console.app_status import FunctionAppSummary, list_order, summarise
from console.settings import Settings


def list_function_apps(settings: Settings, aks_token: str) -> list[FunctionAppSummary]:
    now = datetime.now(UTC)
    with cluster.api_client_for(settings, aks_token) as api_client:
        deployments = cluster.list_labelled_deployments(api_client, settings.app_namespaces)
        scaled_apps = scaled_apps_by_namespace(api_client, deployments)
        summaries = []
        for deployment in deployments:
            pods = cluster.list_instances(api_client, deployment)
            is_scaled_by_keda = deployment.metadata.name in scaled_apps[deployment.metadata.namespace]
            summaries.append(summarise(deployment, pods, is_scaled_by_keda, now))
    return sorted(summaries, key=list_order)


def scaled_apps_by_namespace(api_client, deployments: list) -> dict[str, set[str]]:
    """The names of the Deployments a KEDA ScaledObject targets, per namespace: one call per namespace, not per app."""
    scaled_apps = {}
    for namespace in {deployment.metadata.namespace for deployment in deployments}:
        scaled_objects = cluster.list_scaled_objects(api_client, namespace)
        scaled_apps[namespace] = {scale_target_name(scaled_object) for scaled_object in scaled_objects}
    return scaled_apps


def scale_target_name(scaled_object: dict) -> str:
    return scaled_object.get("spec", {}).get("scaleTargetRef", {}).get("name", "")
