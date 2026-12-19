"""What the console shows of Function apps, read with the signed-in user's token: the app list with plain-word statuses
(P001-C02) and an app's page with its functions (D51), instances, scaling (P001-C03) and settings (P001-C05). The reads
are in console.cluster, the rules in console.app_status, console.declared_functions, console.scaling and
console.app_settings."""

from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache, partial

from console import cluster
from console.app_settings import Setting, settings_of
from console.app_status import FunctionAppSummary, list_order, summarise
from console.changes import console_settings_name, is_opted_in_to_console_settings
from console.declared_functions import DeclaredFunction, declared_functions, trigger_summary
from console.permissions import ChangePermissions, change_permissions
from console.scaling import Instance, KedaScaling, instances_of, keda_scaling, scaled_object_for
from console.settings import Settings


@dataclass(frozen=True)
class FunctionAppDetails:
    summary: FunctionAppSummary
    functions: tuple[DeclaredFunction, ...]
    instances: list[Instance]
    scaling: KedaScaling | None
    settings: list[Setting]
    permissions: ChangePermissions
    is_opted_in_to_console_settings: bool
    console_settings: dict[str, str]


def list_function_apps(settings: Settings, aks_token: str) -> list[FunctionAppSummary]:
    now = datetime.now(UTC)
    with cluster.api_client_for(settings, aks_token) as api_client:
        deployments = cluster.list_labelled_deployments(api_client, settings.app_namespaces)
        scaled_objects = scaled_objects_by_namespace(api_client, deployments)
        summaries = []
        for deployment in deployments:
            pods = cluster.list_instances(api_client, deployment)
            namespace_scaled_objects = scaled_objects[deployment.metadata.namespace]
            scaled_object = scaled_object_for(namespace_scaled_objects, deployment.metadata.name)
            trigger = trigger_of(deployment, scaled_object)
            summaries.append(summarise(deployment, pods, scaled_object is not None, trigger, now))
    return sorted(summaries, key=list_order)


def trigger_of(deployment, scaled_object: dict | None) -> str:
    keda_triggers = keda_scaling(scaled_object).triggers if scaled_object else ()
    return trigger_summary(declared_functions(deployment), keda_triggers)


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
        # Each config map is read once, however many settings come from it.
        read_config_map = cache(partial(cluster.read_config_map_data, api_client, namespace))
        console_config_map = console_settings_name(name)
        # The Functions host is the app's first container; a sidecar's settings are not the app's.
        app_settings = settings_of(deployment.spec.template.spec.containers[0], read_config_map, console_config_map)
        permissions = change_permissions(api_client, namespace, name, is_scaled_by_keda=scaled_object is not None)
        is_opted_in = is_opted_in_to_console_settings(deployment)
        console_settings = (read_config_map(console_config_map) or {}) if is_opted_in else {}
    return FunctionAppDetails(
        summary=summarise(deployment, pods, scaled_object is not None, trigger_of(deployment, scaled_object), now),
        functions=declared_functions(deployment),
        instances=instances_of(pods, now),
        scaling=keda_scaling(scaled_object) if scaled_object else None,
        settings=app_settings,
        permissions=permissions,
        is_opted_in_to_console_settings=is_opted_in,
        console_settings=console_settings,
    )
