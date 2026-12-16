"""An app's deployment history (P002-C04, design D6): the revisions the cluster keeps as the Deployment's ReplicaSets
(by default the current one and the ten before it), newest first. A revision with the same image as the one before it is a restart or a settings
change, not a new deployment."""

from dataclasses import dataclass

from kubernetes import client as kubernetes

from console.app_status import image_tag

REVISION_ANNOTATION = "deployment.kubernetes.io/revision"


@dataclass(frozen=True)
class Revision:
    number: int
    image_tag: str
    created: str
    is_current: bool
    is_restart: bool


def deployment_history(api_client, deployment) -> list[Revision]:
    namespace = deployment.metadata.namespace
    selector = ",".join(
        f"{key}={value}" for key, value in sorted((deployment.spec.selector.match_labels or {}).items())
    )
    replica_sets = (
        kubernetes.AppsV1Api(api_client).list_namespaced_replica_set(namespace, label_selector=selector).items
    )
    owned = [replica_set for replica_set in replica_sets if is_owned_by(replica_set, deployment.metadata.name)]
    current_number = revision_number(deployment.metadata)
    return revisions_newest_first(owned, current_number)


def is_owned_by(replica_set, deployment_name: str) -> bool:
    owners = replica_set.metadata.owner_references or []
    return any(owner.kind == "Deployment" and owner.name == deployment_name for owner in owners)


def revision_number(metadata) -> int:
    return int((metadata.annotations or {}).get(REVISION_ANNOTATION, "0"))


def revisions_newest_first(replica_sets: list, current_number: int) -> list[Revision]:
    oldest_first = sorted(replica_sets, key=lambda replica_set: revision_number(replica_set.metadata))
    revisions = []
    previous_image = None
    for replica_set in oldest_first:
        image = replica_set.spec.template.spec.containers[0].image
        number = revision_number(replica_set.metadata)
        created = replica_set.metadata.creation_timestamp
        revisions.append(
            Revision(
                number=number,
                image_tag=image_tag(image),
                created=created.strftime("%Y-%m-%d %H:%M UTC") if created else "unknown",
                is_current=number == current_number,
                is_restart=image == previous_image,
            )
        )
        previous_image = image
    return list(reversed(revisions))
