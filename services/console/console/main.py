"""The console's web application: wires settings, identity, sessions and pages together (ADR-0001, ADR-0004)."""

from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from console import auth
from console.identity import IdentityProvider, MsalIdentityProvider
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

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, user: auth.CurrentUser) -> HTMLResponse:
        return app.state.templates.TemplateResponse(request, "home.html", {"user": user})

    return app


def create_app_from_environment() -> FastAPI:
    """Entry point for uvicorn in the container (--factory)."""
    settings = load_settings()
    return create_app(settings, MsalIdentityProvider(settings))
