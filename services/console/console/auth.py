"""Sign-in, sign-out and the dependency that guards every page (P001-C01-AC1)."""

from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.requests import HTTPConnection

from console.identity import IdentityProvider, SignedInUser, SignInError
from console.sessions import COOKIE_NAME, SessionStore

router = APIRouter()


class SignInRequired(Exception):
    """Raised by require_user; the app turns it into a redirect to /signin."""

    def __init__(self, return_to: str) -> None:
        self.return_to = return_to


def get_identity(request: Request) -> IdentityProvider:
    return request.app.state.identity


def get_sessions(request: Request) -> SessionStore:
    return request.app.state.sessions


Identity = Annotated[IdentityProvider, Depends(get_identity)]
Sessions = Annotated[SessionStore, Depends(get_sessions)]


def require_user(request: Request, sessions: Sessions) -> SignedInUser:
    session = sessions.get(request.cookies.get(COOKIE_NAME))
    if session is None or session.user is None:
        raise SignInRequired(return_to=request.url.path)
    return session.user


CurrentUser = Annotated[SignedInUser, Depends(require_user)]


def signed_in_user(connection: HTTPConnection) -> SignedInUser | None:
    """The user of the session cookie, for a WebSocket, which cannot be redirected to the sign-in page."""
    session = connection.app.state.sessions.get(connection.cookies.get(COOKIE_NAME))
    if session is None:
        return None
    return session.user


def safe_return_path(path: str | None) -> str:
    """Only local paths: the sign-in must never send the user to another site."""
    if not path or not path.startswith("/") or path.startswith("//") or urlparse(path).netloc:
        return "/"
    return path


@router.get("/signin")
def sign_in(
    request: Request,
    identity: Identity,
    sessions: Sessions,
    return_to: str = "/",
) -> RedirectResponse:
    session_id, session = sessions.create()
    start = identity.start_sign_in()
    session.pending_flow = start.flow
    session.return_to = safe_return_path(return_to)
    response = RedirectResponse(start.authorization_url, status_code=302)
    set_session_cookie(request, response, session_id)
    return response


@router.get("/auth/callback", response_model=None)
def complete_sign_in(
    request: Request,
    identity: Identity,
    sessions: Sessions,
) -> RedirectResponse | HTMLResponse:
    session = sessions.get(request.cookies.get(COOKIE_NAME))
    if session is None or session.pending_flow is None:
        return RedirectResponse("/signin", status_code=302)
    try:
        session.user = identity.finish_sign_in(session.pending_flow, dict(request.query_params))
    except (SignInError, ValueError) as error:
        return sign_in_failed(request, str(error))
    finally:
        session.pending_flow = None
    return RedirectResponse(session.return_to, status_code=302)


@router.get("/signout")
def sign_out(request: Request, sessions: Sessions) -> RedirectResponse:
    sessions.delete(request.cookies.get(COOKIE_NAME))
    response = RedirectResponse("/signed-out", status_code=302)
    response.delete_cookie(COOKIE_NAME)
    return response


@router.get("/signed-out", response_class=HTMLResponse)
def signed_out(request: Request) -> HTMLResponse:
    return request.app.state.templates.TemplateResponse(request, "signed_out.html")


def sign_in_failed(request: Request, reason: str) -> HTMLResponse:
    return request.app.state.templates.TemplateResponse(
        request, "sign_in_failed.html", {"reason": reason}, status_code=401
    )


def set_session_cookie(request: Request, response: RedirectResponse, session_id: str) -> None:
    is_https = request.app.state.settings.is_https
    response.set_cookie(COOKIE_NAME, session_id, httponly=True, secure=is_https, samesite="lax")
