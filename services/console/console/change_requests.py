"""The guard in front of every change (design D5 of m2-manage-function-apps): a change is an HTML form posted by a page
of the console, with the session's change token. Cookies are sent with posts from any site, so the cookie alone does not
prove the user meant the change."""

from urllib.parse import parse_qs, urlparse

from fastapi import Request

from console.sessions import COOKIE_NAME, Session

CHANGE_TOKEN_FIELD = "change_token"


class ChangeRefusedError(Exception):
    """The post is not a change the user made from the console; the message is safe to show."""


async def read_change_form(request: Request) -> dict[str, str]:
    """The posted fields, each with its first value, once the post is known to come from the user's console page."""
    session = request.app.state.sessions.get(request.cookies.get(COOKIE_NAME))
    if session is None or session.user is None:
        raise ChangeRefusedError("Your session has ended; sign in again.")
    if not is_from_console_page(request.headers.get("origin"), request.app.state.settings.public_url):
        raise ChangeRefusedError("This change was not sent from a page of the console.")
    form = parse_form(await request.body())
    if form.get(CHANGE_TOKEN_FIELD) != session.change_token:
        raise ChangeRefusedError("This form has expired; reload the page and try again.")
    return form


def parse_form(body: bytes) -> dict[str, str]:
    """An application/x-www-form-urlencoded body, read with the standard library (no form-parsing dependency)."""
    fields = parse_qs(body.decode("utf-8"), keep_blank_values=True)
    return {name: values[0] for name, values in fields.items()}


def is_from_console_page(origin: str | None, public_url: str) -> bool:
    """Browsers send Origin with every post; a missing one is allowed for clients that never cross sites."""
    if origin is None:
        return True
    console_url = urlparse(public_url)
    return origin == f"{console_url.scheme}://{console_url.netloc}"


def change_token_of(session: Session | None) -> str:
    return session.change_token if session else ""
