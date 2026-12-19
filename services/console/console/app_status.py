"""A Function app's status in plain words, from its Deployment and Pods (design decision D7, P001-C02): Running, Idle,
Starting or Failing with a reason, so that a developer understands it without knowing Kubernetes."""

from dataclasses import dataclass
from datetime import datetime, timedelta

FAILING = "Failing"
# D7: an app whose instances are still not ready after this long is failing, not starting.
NOT_READY_LIMIT = timedelta(minutes=2)
IMAGE_NOT_FOUND_REASONS = {"ErrImagePull", "ImagePullBackOff", "InvalidImageName"}
CRASHING_REASONS = {"CrashLoopBackOff"}


@dataclass(frozen=True)
class AppStatus:
    label: str
    reason: str = ""

    @property
    def is_failing(self) -> bool:
        return self.label == FAILING

    @property
    def text(self) -> str:
        if not self.reason:
            return self.label
        return f"{self.label} ({self.reason})"


@dataclass(frozen=True)
class FunctionAppSummary:
    name: str
    namespace: str
    image_tag: str
    ready_instances: int
    desired_instances: int
    status: AppStatus
    # The functions' triggers in a few words (D51); empty when nothing is declared.
    trigger: str


def summarise(deployment, pods: list, is_scaled_by_keda: bool, trigger: str, now: datetime) -> FunctionAppSummary:
    desired = desired_instances(deployment)
    ready = ready_instances(deployment)
    return FunctionAppSummary(
        name=deployment.metadata.name,
        namespace=deployment.metadata.namespace,
        image_tag=image_tag(deployment.spec.template.spec.containers[0].image),
        ready_instances=ready,
        desired_instances=desired,
        status=app_status(desired, ready, pods, is_scaled_by_keda, now),
        trigger=trigger,
    )


def desired_instances(deployment) -> int:
    # Kubernetes defaults an unset replica count to 1.
    if deployment.spec.replicas is None:
        return 1
    return deployment.spec.replicas


def ready_instances(deployment) -> int:
    if deployment.status is None:
        return 0
    return deployment.status.ready_replicas or 0


def list_order(app: FunctionAppSummary) -> tuple[bool, str, str]:
    """Failing apps first (P001-C02-US2), then by namespace and name."""
    return (not app.status.is_failing, app.namespace, app.name)


def app_status(desired: int, ready: int, pods: list, is_scaled_by_keda: bool, now: datetime) -> AppStatus:
    failure = failure_reason(pods, is_short_of_instances=ready < desired, now=now)
    if failure:
        return AppStatus(FAILING, failure)
    if desired == 0 and is_scaled_by_keda:
        return AppStatus("Idle", "scaled to zero")
    if desired == 0:
        return AppStatus("Idle", "no instance requested")
    if ready >= desired:
        return AppStatus("Running")
    return AppStatus("Starting")


def failure_reason(pods: list, is_short_of_instances: bool, now: datetime) -> str:
    for pod in pods:
        for reason in waiting_reasons(pod):
            if reason in IMAGE_NOT_FOUND_REASONS:
                return "image not found"
            if reason in CRASHING_REASONS:
                return "keeps crashing after it starts"
    # Kubernetes does not record since when an app is short of instances: the age of its oldest instance that is
    # still not ready stands for it.
    if is_short_of_instances and any(is_stuck_starting(pod, now) for pod in pods):
        return "instances not ready after 2 minutes"
    return ""


def waiting_reasons(pod) -> list[str]:
    statuses = (pod.status.container_statuses or []) if pod.status else []
    return [status.state.waiting.reason for status in statuses if status.state and status.state.waiting]


def is_ready(pod) -> bool:
    conditions = (pod.status.conditions or []) if pod.status else []
    return any(condition.type == "Ready" and condition.status == "True" for condition in conditions)


def is_stuck_starting(pod, now: datetime) -> bool:
    is_stopping = pod.metadata.deletion_timestamp is not None
    if is_stopping or is_ready(pod) or pod.metadata.creation_timestamp is None:
        return False
    return now - pod.metadata.creation_timestamp > NOT_READY_LIMIT


def image_tag(image: str) -> str:
    """The tag (or short digest) of a container image reference; Kubernetes pulls `latest` when there is none."""
    if "@" in image:
        digest = image.split("@", 1)[1]
        return digest[: len("sha256:") + 12]
    last_segment = image.rsplit("/", 1)[-1]
    if ":" in last_segment:
        return last_segment.split(":", 1)[1]
    return "latest"
