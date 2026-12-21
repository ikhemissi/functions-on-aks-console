"""The console's web application: wires settings, identity, sessions and pages together (ADR-0001, ADR-0004)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from console import auth, change_routes, debug_routes, instance_list
from console.apps import list_function_apps, read_function_app
from console.change_requests import change_token_of
from console.cluster import AppNotFoundError, NoAccessError
from console.console_socket import serve_instance_console
from console.identity import IdentityProvider, MsalIdentityProvider, SignInError
from console.instances import open_exec as open_kubernetes_exec
from console.instances import run_in_instance as run_with_kubernetes_exec
from console.log_socket import serve_app_logs
from console.logs import PREVIOUS_LOG_LINES, InstanceNotFoundError, read_previous_log
from console.sessions import COOKIE_NAME, SessionStore
from console.settings import Settings, load_settings, observability_link

TEMPLATES_DIR = Path(__file__).parent / "templates"
# The stylesheet and icons are served by the console itself: pages load nothing from another origin (D48, ADR-0005).
STATIC_DIR = Path(__file__).parent / "static"


class RevalidatedStaticFiles(StaticFiles):
    """The console's own assets, which the browser checks again (ETag, 304) before each use: without the header it
    kept a stylesheet from before a deploy and showed the new page with the old look (2026-12-21)."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(
    settings: Settings,
    identity: IdentityProvider,
    run_in_instance=run_with_kubernetes_exec,
    clock=None,
    open_exec=open_kubernetes_exec,
) -> FastAPI:
    """`run_in_instance` and `clock` are replaced in tests: commands in instances need a cluster, idle limits time."""
    app = FastAPI(title="Functions on AKS console", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.identity = identity
    app.state.run_in_instance = run_in_instance
    app.state.open_exec = open_exec
    app.state.clock = clock or (lambda: datetime.now(UTC))
    app.state.sessions = SessionStore(lifetime=timedelta(hours=settings.session_hours))
    app.state.templates = Jinja2Templates(directory=TEMPLATES_DIR)
    app.state.templates.env.globals["cluster_name"] = settings.cluster_name
    app.mount("/static", RevalidatedStaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(auth.router)
    app.include_router(change_routes.router)
    app.include_router(debug_routes.router)
    app.include_router(instance_list.router)

    @app.exception_handler(auth.SignInRequired)
    def redirect_to_sign_in(request: Request, error: auth.SignInRequired) -> RedirectResponse:
        return RedirectResponse(f"/signin?return_to={quote(error.return_to)}", status_code=302)

    @app.get("/healthz", response_class=PlainTextResponse)
    def health() -> str:
        return "ok"

    @app.exception_handler(SignInError)
    def sign_in_again(request: Request, error: SignInError) -> RedirectResponse:
        return RedirectResponse(f"/signin?return_to={quote(request.url.path)}", status_code=302)

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, user: auth.CurrentUser) -> HTMLResponse:
        aks_token = identity.aks_token(user.account_id)
        try:
            function_apps = list_function_apps(settings, aks_token)
        except NoAccessError:
            return app.state.templates.TemplateResponse(request, "no_access.html", {"user": user})
        return app.state.templates.TemplateResponse(request, "home.html", {"user": user, "apps": function_apps})

    @app.get("/apps/{namespace}/{name}", response_class=HTMLResponse)
    def app_page(request: Request, user: auth.CurrentUser, namespace: str, name: str) -> HTMLResponse:
        aks_token = identity.aks_token(user.account_id)
        templates = app.state.templates
        try:
            details = read_function_app(settings, aks_token, namespace, name)
        except NoAccessError:
            return templates.TemplateResponse(request, "no_access.html", {"user": user}, status_code=403)
        except AppNotFoundError:
            context = {"user": user, "namespace": namespace, "name": name}
            return templates.TemplateResponse(request, "app_not_found.html", context, status_code=404)
        session = app.state.sessions.get(request.cookies.get(COOKIE_NAME))
        context = {
            "user": user,
            "app": details,
            "change_token": change_token_of(session),
            "done": request.query_params.get("done", ""),
            "observability_url": observability_link(settings.observability_url, namespace, name),
        }
        return templates.TemplateResponse(request, "app.html", context)

    @app.get("/apps/{namespace}/{name}/logs", response_class=HTMLResponse)
    def log_page(request: Request, user: auth.CurrentUser, namespace: str, name: str) -> HTMLResponse:
        """The page only: its script opens the WebSocket at the same path, which checks the user's access."""
        context = {"user": user, "namespace": namespace, "name": name}
        return app.state.templates.TemplateResponse(request, "logs.html", context)

    @app.websocket("/apps/{namespace}/{name}/logs")
    async def log_stream(websocket: WebSocket, namespace: str, name: str) -> None:
        await serve_app_logs(websocket, namespace, name)

    @app.websocket("/apps/{namespace}/{name}/instances/{instance}/console/socket")
    async def console_socket(websocket: WebSocket, namespace: str, name: str, instance: str) -> None:
        await serve_instance_console(websocket, namespace, name, instance)

    @app.get("/apps/{namespace}/{name}/instances/{instance}/previous-logs", response_class=HTMLResponse)
    def previous_log_page(
        request: Request, user: auth.CurrentUser, namespace: str, name: str, instance: str
    ) -> HTMLResponse:
        aks_token = identity.aks_token(user.account_id)
        templates = app.state.templates
        context = {"user": user, "namespace": namespace, "name": name, "instance": instance}
        try:
            previous_log = read_previous_log(settings, aks_token, namespace, name, instance)
        except NoAccessError:
            return templates.TemplateResponse(request, "no_access.html", {"user": user}, status_code=403)
        except AppNotFoundError:
            return templates.TemplateResponse(request, "app_not_found.html", context, status_code=404)
        except InstanceNotFoundError:
            context["is_known_instance"] = False
            return templates.TemplateResponse(request, "previous_logs.html", context, status_code=404)
        context.update(is_known_instance=True, previous_log=previous_log, line_count=PREVIOUS_LOG_LINES)
        return templates.TemplateResponse(request, "previous_logs.html", context)

    return app


def create_app_from_environment() -> FastAPI:
    """Entry point for uvicorn in the container (--factory)."""
    settings = load_settings()
    return create_app(settings, MsalIdentityProvider(settings))
