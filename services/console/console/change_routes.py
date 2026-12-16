"""The pages that change an app or show its history (P002-C01 to C04). Each change is read through the change guard
(console.change_requests), made with the user's own token, and answered with a redirect to the app page saying what
was done, or a page saying why it was refused."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from kubernetes import client as kubernetes
from starlette.concurrency import run_in_threadpool

from console import auth, changes, cluster
from console.change_requests import ChangeRefusedError, read_change_form
from console.history import deployment_history
from console.permissions import NOT_ALLOWED_REASON
from console.scaling import scaled_object_for

router = APIRouter()
HTTP_FORBIDDEN = 403


def app_url(namespace: str, name: str) -> str:
    return f"/apps/{namespace}/{name}"


def refused(request: Request, reason: str, namespace: str, name: str, status_code: int) -> HTMLResponse:
    context = {"reason": reason, "namespace": namespace, "name": name}
    return request.app.state.templates.TemplateResponse(
        request, "change_refused.html", context, status_code=status_code
    )


async def make_change(request: Request, namespace: str, name: str, change) -> HTMLResponse | RedirectResponse:
    """Runs `change(api_client, deployment, form)` for a guarded post; returns where the browser goes next."""
    try:
        form = await read_change_form(request)
    except ChangeRefusedError as error:
        return refused(request, str(error), namespace, name, HTTP_FORBIDDEN)
    user = auth.signed_in_user(request)
    aks_token = request.app.state.identity.aks_token(user.account_id)
    try:
        # The Kubernetes client blocks: off the event loop, so that other pages and the health probe keep answering.
        done = await run_in_threadpool(apply_change, request, aks_token, namespace, name, form, change)
    except changes.InvalidChangeError as error:
        return refused(request, str(error), namespace, name, 400)
    except cluster.NoAccessError:
        return refused(request, NOT_ALLOWED_REASON, namespace, name, HTTP_FORBIDDEN)
    except kubernetes.ApiException as error:
        if error.status != HTTP_FORBIDDEN:
            raise
        return refused(request, NOT_ALLOWED_REASON, namespace, name, HTTP_FORBIDDEN)
    return RedirectResponse(f"{app_url(namespace, name)}?done={done}", status_code=303)


def apply_change(request: Request, aks_token: str, namespace: str, name: str, form: dict[str, str], change) -> str:
    with cluster.api_client_for(request.app.state.settings, aks_token) as api_client:
        deployment = cluster.read_labelled_deployment(api_client, namespace, name)
        return change(api_client, deployment, form)


def restart(api_client, deployment, form: dict[str, str]) -> str:
    changes.restart_app(api_client, deployment.metadata.namespace, deployment.metadata.name)
    return "restart"


def scale(api_client, deployment, form: dict[str, str]) -> str:
    namespace, name = deployment.metadata.namespace, deployment.metadata.name
    if scaled_object_for(cluster.list_scaled_objects(api_client, namespace), name) is None:
        count = changes.parse_instance_count(form.get("instances", ""), "The number of instances")
        changes.set_instance_count(api_client, namespace, name, count)
        return "scaling"
    limits = changes.parse_scaling_limits(form.get("minimum", ""), form.get("maximum", ""))
    changes.set_scaling_limits(api_client, namespace, name, limits)
    return "scaling"


def save_settings(api_client, deployment, form: dict[str, str]) -> str:
    if not changes.is_opted_in_to_console_settings(deployment):
        raise changes.InvalidChangeError("This app does not read settings from the console; see its settings section.")
    names_set_by_deployment = changes.deployment_setting_names(deployment)
    settings = changes.parse_console_settings(form.get("settings", ""), names_set_by_deployment)
    changes.save_console_settings(api_client, deployment.metadata.namespace, deployment.metadata.name, settings)
    return "settings"


@router.post("/apps/{namespace}/{name}/restart", response_model=None)
async def restart_page(request: Request, user: auth.CurrentUser, namespace: str, name: str):
    return await make_change(request, namespace, name, restart)


@router.post("/apps/{namespace}/{name}/scaling", response_model=None)
async def scaling_page(request: Request, user: auth.CurrentUser, namespace: str, name: str):
    return await make_change(request, namespace, name, scale)


@router.post("/apps/{namespace}/{name}/settings", response_model=None)
async def settings_page(request: Request, user: auth.CurrentUser, namespace: str, name: str):
    return await make_change(request, namespace, name, save_settings)


@router.get("/apps/{namespace}/{name}/history", response_class=HTMLResponse)
def history_page(request: Request, user: auth.CurrentUser, namespace: str, name: str) -> HTMLResponse:
    templates = request.app.state.templates
    aks_token = request.app.state.identity.aks_token(user.account_id)
    context = {"user": user, "namespace": namespace, "name": name}
    try:
        with cluster.api_client_for(request.app.state.settings, aks_token) as api_client:
            deployment = cluster.read_labelled_deployment(api_client, namespace, name)
            context["revisions"] = deployment_history(api_client, deployment)
    except cluster.NoAccessError:
        return templates.TemplateResponse(request, "no_access.html", {"user": user}, status_code=HTTP_FORBIDDEN)
    except cluster.AppNotFoundError:
        return templates.TemplateResponse(request, "app_not_found.html", context, status_code=404)
    return templates.TemplateResponse(request, "history.html", context)
