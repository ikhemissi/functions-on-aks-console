"""The instances table of an app page on its own (P005-C03-AC4; design D6 of m5-console-design): the page fetches it
again every 10 seconds. It reads only the app's Deployment and Pods, as the signed-in user, so the access check is the
app page's: a user who may not read the app gets a refusal, not the table."""

from datetime import UTC, datetime

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from console import auth, cluster
from console.scaling import Instance, instances_of

router = APIRouter()
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404


def read_instances(request: Request, user, namespace: str, name: str) -> list[Instance]:
    aks_token = request.app.state.identity.aks_token(user.account_id)
    with cluster.api_client_for(request.app.state.settings, aks_token) as api_client:
        deployment = cluster.read_labelled_deployment(api_client, namespace, name)
        pods = cluster.list_instances(api_client, deployment)
    return instances_of(pods, datetime.now(UTC))


# A plain `def`: FastAPI runs it in a thread, so the cluster reads do not stop the event loop (Known pitfalls).
@router.get("/apps/{namespace}/{name}/instances", response_class=HTMLResponse)
def instances_table(request: Request, user: auth.CurrentUser, namespace: str, name: str) -> HTMLResponse:
    try:
        instances = read_instances(request, user, namespace, name)
    except cluster.NoAccessError:
        return HTMLResponse("<p>Your role does not allow reading this app.</p>", status_code=HTTP_FORBIDDEN)
    except cluster.AppNotFoundError:
        return HTMLResponse("<p>This app is no longer on the cluster.</p>", status_code=HTTP_NOT_FOUND)
    context = {"instances": instances, "namespace": namespace, "name": name, "is_fragment": True}
    return request.app.state.templates.TemplateResponse(request, "instances_table.html", context)
