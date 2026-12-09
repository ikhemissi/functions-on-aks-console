"""What the console shows of Function apps, read with the signed-in user's token: the app list with plain-word statuses
(P001-C02) and an app's page with its instances and scaling (P001-C03). The reads are in console.cluster, the rules in
console.app_status and console.scaling."""

from dataclasses import dataclass
from datetime import UTC, datetime

from console import cluster
from console.app_status import FunctionAppSummary, list_order, summarise
from console.scaling import Instance, KedaScaling, instances_of, keda_scaling, scaled_object_for
from console.settings import Settings


@dataclass(frozen=True)
class FunctionAppDetails:
    summary: FunctionAppSummary
    instances: list[Instance]
    scaling: KedaScaling | None


def list_function_apps(settings: Settings, aks_token: str) -> list[FunctionAppSummary]:
    now = datetime.now(UTC)
    with cluster.api_client_for(settings, aks_token) as api_client:
        deployments = cluster.list_labelled_deployments(api_client, settings.app_namespaces)
        scaled_objects = scaled_objects_by_namespace(api_client, deployments)
        summaries = []
        for deployment in deployments:
            pods = cluster.list_instances(api_client, deployment)
            namespace_scaled_objects = scaled_objects[deployment.metadata.namespace]
            is_scaled_by_keda = scaled_object_for(namespace_scaled_objects, deployment.metadata.name) is not None
            summaries.append(summarise(deployment, pods, is_scaled_by_keda, now))
    return sorted(summaries, key=list_order)


def scaled_objects_by_namespace(api_client, deployments: list) -> dict[str, list[dict]]:
    """One call per namespace, not per app."""
    namespaces = {deployment.metadata.namespace for deployment in deployments}
    return {namespace: cluster.list_scaled_objects(api_client, namespace) for namespace in namespaces}


def read_function_app(settings: Settings, aks_token: str, namespace: str, name: str) -> FunctionAppDetails:
    now = datetime.now(UTC)
    with cluster.api_client_for(settings, aks_token) as api_client:
        deployment = cluster.read_labelled_deployment(api_client, namespace, name)
        pods = cluster.list_instances(api_client, deployment)
        scaled_object = scaled_object_for(cluster.list_scaled_objects(api_client, namespace), name)
    return FunctionAppDetails(
        summary=summarise(deployment, pods, scaled_object is not None, now),
        instances=instances_of(pods, now),
        scaling=keda_scaling(scaled_object) if scaled_object else None,
    )
