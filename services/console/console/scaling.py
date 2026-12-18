"""An app's instances and what scales them, in plain words (P001-C03): each Pod's state, age, restarts and node, and the
KEDA ScaledObject targeting the app, if any (ADR-0003)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from console.app_status import CRASHING_REASONS, IMAGE_NOT_FOUND_REASONS, is_ready, waiting_reasons

# KEDA's own defaults when a ScaledObject leaves the bounds out (apis/keda/v1alpha1/scaledobject_types.go in
# github.com/kedacore/keda: minReplicaCount 0, maxReplicaCount 100).
KEDA_DEFAULT_MINIMUM = 0
KEDA_DEFAULT_MAXIMUM = 100
# The scalers a Function app most often uses; any other trigger is shown with KEDA's own name.
TRIGGER_NAMES = {
    "azure-queue": "Storage queue",
    "azure-blob": "Blob storage",
    "azure-servicebus": "Service Bus",
    "azure-eventhub": "Event Hubs",
    "kafka": "Kafka topic",
    "rabbitmq": "RabbitMQ queue",
    "cron": "Schedule",
    "cpu": "CPU",
    "memory": "Memory",
    "prometheus": "Prometheus metric",
}
# The scheduler's words for a resource no node has room for, and the console's.
SCHEDULER_SHORTAGES = {"Insufficient cpu": "CPU", "Insufficient memory": "memory"}


@dataclass(frozen=True)
class Instance:
    name: str
    state: str
    age: str
    # The exact start, shown on hover next to the relative age (P005-C03-AC4); empty when Kubernetes has none.
    started_utc: str
    restart_count: int
    node: str


@dataclass(frozen=True)
class KedaScaling:
    triggers: tuple[str, ...]
    minimum: int
    maximum: int


def instances_of(pods: list, now: datetime) -> list[Instance]:
    instances = [instance_of(pod, now) for pod in pods]
    return sorted(instances, key=lambda instance: instance.name)


def instance_of(pod, now: datetime) -> Instance:
    statuses = (pod.status.container_statuses or []) if pod.status else []
    created = pod.metadata.creation_timestamp
    return Instance(
        name=pod.metadata.name,
        state=instance_state(pod),
        age=format_age(now - created) if created else "unknown",
        started_utc=format_utc(created) if created else "",
        restart_count=sum(status.restart_count for status in statuses),
        node=node_of(pod),
    )


def node_of(pod) -> str:
    """The pod's node or, while it has none, the scheduler's reason in plain words (D36)."""
    if pod.spec.node_name:
        return pod.spec.node_name
    conditions = (pod.status.conditions or []) if pod.status else []
    unschedulable = next(
        (
            condition
            for condition in conditions
            if condition.type == "PodScheduled" and condition.status == "False" and condition.reason == "Unschedulable"
        ),
        None,
    )
    if unschedulable is None:
        return "not placed on a node yet"
    return f"not placed on a node yet: {why_unschedulable(unschedulable.message or '')}"


def why_unschedulable(scheduler_message: str) -> str:
    """The scheduler writes, for example, "0/2 nodes are available: 2 Insufficient cpu."."""
    missing = [words for marker, words in SCHEDULER_SHORTAGES.items() if marker in scheduler_message]
    if missing:
        return f"no node has enough free {' or '.join(missing)}"
    return scheduler_message or "the scheduler gave no reason"


def instance_state(pod) -> str:
    if pod.metadata.deletion_timestamp is not None:
        return "Stopping"
    for reason in waiting_reasons(pod):
        if reason in IMAGE_NOT_FOUND_REASONS:
            return "Failing (image not found)"
        if reason in CRASHING_REASONS:
            return "Failing (keeps crashing after it starts)"
    if is_ready(pod):
        return "Ready"
    if pod.status and pod.status.phase in ("Succeeded", "Failed"):
        return "Stopped"
    return "Starting"


def format_age(age: timedelta) -> str:
    seconds = max(int(age.total_seconds()), 0)
    if seconds < 120:
        return f"{seconds} s"
    if seconds < 2 * 3600:
        return f"{seconds // 60} min"
    if seconds < 2 * 86400:
        return f"{seconds // 3600} h"
    return f"{seconds // 86400} d"


def format_utc(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def scaled_object_for(scaled_objects: list[dict], app_name: str) -> dict | None:
    """The ScaledObject whose target is the app's Deployment (KEDA's default target kind)."""
    for scaled_object in scaled_objects:
        target = scaled_object.get("spec", {}).get("scaleTargetRef", {})
        is_deployment = target.get("kind", "Deployment") == "Deployment"
        if is_deployment and target.get("name") == app_name:
            return scaled_object
    return None


def keda_scaling(scaled_object: dict) -> KedaScaling:
    spec = scaled_object.get("spec", {})
    trigger_types = [trigger.get("type", "") for trigger in spec.get("triggers", [])]
    return KedaScaling(
        triggers=tuple(TRIGGER_NAMES.get(trigger_type, trigger_type) for trigger_type in trigger_types),
        minimum=spec.get("minReplicaCount", KEDA_DEFAULT_MINIMUM),
        maximum=spec.get("maxReplicaCount", KEDA_DEFAULT_MAXIMUM),
    )
