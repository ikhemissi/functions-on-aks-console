"""The changes an operator makes on an app (P002-C01 to C03), each with the signed-in user's token (ADR-0002) so that the
cluster authorises it and its audit log names the person. Restarts and scaling limits patch what the app's pipeline
deployed (design D1, D2); settings go to the ConfigMap the console owns (ADR-0006, design D4)."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from kubernetes import client as kubernetes

from console import cluster

RESTARTED_AT_ANNOTATION = "kubectl.kubernetes.io/restartedAt"
MINIMUM_INSTANCES = 0
MAXIMUM_INSTANCES = 100
SETTING_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")


class InvalidChangeError(ValueError):
    """The change is refused before anything is written; the message says why, for the operator."""


@dataclass(frozen=True)
class ScalingLimits:
    minimum: int
    maximum: int


def console_settings_name(app_name: str) -> str:
    """The ConfigMap the console owns for an app (ADR-0006)."""
    return f"{app_name}-console-settings"


def restart_app(api_client, namespace: str, name: str) -> None:
    """A rolling restart, as `kubectl rollout restart` does it: a new pod template, replaced per the app's strategy."""
    restarted_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    patch = {"spec": {"template": {"metadata": {"annotations": {RESTARTED_AT_ANNOTATION: restarted_at}}}}}
    kubernetes.AppsV1Api(api_client).patch_namespaced_deployment(name, namespace, patch)


def parse_instance_count(value: str, label: str) -> int:
    try:
        count = int(value.strip())
    except ValueError:
        raise InvalidChangeError(f"{label} must be a whole number.") from None
    if not MINIMUM_INSTANCES <= count <= MAXIMUM_INSTANCES:
        raise InvalidChangeError(f"{label} must be between {MINIMUM_INSTANCES} and {MAXIMUM_INSTANCES}.")
    return count


def parse_scaling_limits(minimum: str, maximum: str) -> ScalingLimits:
    limits = ScalingLimits(parse_instance_count(minimum, "The minimum"), parse_instance_count(maximum, "The maximum"))
    if limits.minimum > limits.maximum:
        raise InvalidChangeError("The minimum cannot be above the maximum.")
    return limits


def set_scaling_limits(api_client, namespace: str, name: str, limits: ScalingLimits) -> None:
    """On the app's KEDA ScaledObject, which owns the HPA (KEDA would overwrite a patched HPA)."""
    patch = {"spec": {"minReplicaCount": limits.minimum, "maxReplicaCount": limits.maximum}}
    kubernetes.CustomObjectsApi(api_client).patch_namespaced_custom_object(
        cluster.KEDA_GROUP, cluster.KEDA_VERSION, namespace, cluster.KEDA_SCALED_OBJECTS, name, patch
    )


def set_instance_count(api_client, namespace: str, name: str, count: int) -> None:
    kubernetes.AppsV1Api(api_client).patch_namespaced_deployment(name, namespace, {"spec": {"replicas": count}})


def is_opted_in_to_console_settings(deployment) -> bool:
    """Whether the app's first container reads the ConfigMap the console owns (ADR-0006)."""
    container = deployment.spec.template.spec.containers[0]
    wanted = console_settings_name(deployment.metadata.name)
    return any(source.config_map_ref and source.config_map_ref.name == wanted for source in container.env_from or [])


def deployment_setting_names(deployment) -> set[str]:
    """The names the Deployment sets in `env`, which override any console setting (env wins over envFrom)."""
    return {variable.name for variable in deployment.spec.template.spec.containers[0].env or []}


def parse_console_settings(text: str, names_set_by_deployment: set[str]) -> dict[str, str]:
    """Settings typed as one `NAME=value` per line; blank lines are ignored."""
    settings: dict[str, str] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        name, has_value, value = line.partition("=")
        name = name.strip()
        if not has_value or not SETTING_NAME.match(name):
            raise InvalidChangeError(f"Line {line_number}: write NAME=value, the name in letters, digits, _ . or -.")
        if name in names_set_by_deployment:
            raise InvalidChangeError(f"{name} is set by the deployment; change it in the app's pipeline.")
        if name in settings:
            raise InvalidChangeError(f"{name} appears twice.")
        settings[name] = value
    return settings


def save_console_settings(api_client, namespace: str, app_name: str, settings: dict[str, str]) -> None:
    """Creates or replaces the console's ConfigMap with exactly these settings, then restarts the app to apply them."""
    name = console_settings_name(app_name)
    config_map = kubernetes.V1ConfigMap(
        metadata=kubernetes.V1ObjectMeta(
            name=name, namespace=namespace, labels={"functions-console/settings-of": app_name}
        ),
        data=settings,
    )
    core_api = kubernetes.CoreV1Api(api_client)
    if cluster.read_config_map_data(api_client, namespace, name) is None:
        core_api.create_namespaced_config_map(namespace, config_map)
    else:
        core_api.replace_namespaced_config_map(name, namespace, config_map)
    restart_app(api_client, namespace, app_name)
