"""Which changes the signed-in user may make on an app, asked of the API server with the user's own token
(SelfSubjectAccessReview, design D3 of m2-manage-function-apps), so that the page can disable a change and say why before
the user tries it. The API server still decides on the change itself."""

from dataclasses import dataclass

from kubernetes import client as kubernetes

from console.cluster import KEDA_GROUP, KEDA_SCALED_OBJECTS

NOT_ALLOWED_REASON = "Your role on this namespace does not allow changes."


@dataclass(frozen=True)
class ChangePermissions:
    can_restart: bool
    can_scale: bool
    can_edit_settings: bool

    @property
    def can_change_anything(self) -> bool:
        return self.can_restart or self.can_scale or self.can_edit_settings


def change_permissions(api_client, namespace: str, name: str, is_scaled_by_keda: bool) -> ChangePermissions:
    can_patch_deployment = is_allowed(api_client, "patch", "apps", "deployments", namespace, name)
    if is_scaled_by_keda:
        can_scale = is_allowed(api_client, "patch", KEDA_GROUP, KEDA_SCALED_OBJECTS, namespace, name)
    else:
        can_scale = can_patch_deployment
    can_write_config_maps = is_allowed(api_client, "create", "", "configmaps", namespace) and is_allowed(
        api_client, "update", "", "configmaps", namespace
    )
    return ChangePermissions(
        can_restart=can_patch_deployment,
        can_scale=can_scale,
        # Saving settings restarts the app (ADR-0006), so it needs both.
        can_edit_settings=can_write_config_maps and can_patch_deployment,
    )


def is_allowed(
    api_client, verb: str, group: str, resource: str, namespace: str, name: str | None = None, subresource: str = ""
) -> bool:
    attributes = kubernetes.V1ResourceAttributes(
        verb=verb, group=group, resource=resource, namespace=namespace, name=name, subresource=subresource or None
    )
    review = kubernetes.V1SelfSubjectAccessReview(
        spec=kubernetes.V1SelfSubjectAccessReviewSpec(resource_attributes=attributes)
    )
    try:
        answer = kubernetes.AuthorizationV1Api(api_client).create_self_subject_access_review(review)
    except kubernetes.ApiException:
        # The review itself was refused: leave the change enabled; the API server refuses it on submit if need be.
        return True
    return bool(answer.status and answer.status.allowed)
