"""The console's web application: wires settings, identity, sessions and pages together (ADR-0001, ADR-0004)."""

from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from console import auth
from console.apps import list_function_apps, read_function_app
from console.cluster import AppNotFoundError, NoAccessError
from console.identity import IdentityProvider, MsalIdentityProvider, SignInError
from console.sessions import SessionStore
from console.settings import Settings, load_settings

TEMPLATES_DIR = Path(__file__).parent / "templates"


def create_app(settings: Settings, identity: IdentityProvider) -> FastAPI:
    app = FastAPI(title="Functions on AKS console", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.identity = identity
    app.state.sessions = SessionStore(lifetime=timedelta(hours=settings.session_hours))
    app.state.templates = Jinja2Templates(directory=TEMPLATES_DIR)
    app.include_router(auth.router)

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
        return templates.TemplateResponse(request, "app.html", {"user": user, "app": details})

    return app


def create_app_from_environment() -> FastAPI:
    """Entry point for uvicorn in the container (--factory)."""
    settings = load_settings()
    return create_app(settings, MsalIdentityProvider(settings))
