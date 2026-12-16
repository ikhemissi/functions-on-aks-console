"""Browser sessions, kept in the console's memory (one replica): the cookie holds only a random session id, never a
token. After a restart, users sign in again."""

import secrets
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from console.identity import SignedInUser

COOKIE_NAME = "functions_console_session"


@dataclass
class Session:
    expires_at: datetime
    pending_flow: dict | None = None
    return_to: str = "/"
    user: SignedInUser | None = None
    # Sent with every change form: a post from another site cannot know it (design D5 of m2-manage-function-apps).
    change_token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    # The user's command consoles, one per instance (console.shell.ConsoleState, by console.shell.console_key).
    consoles: dict = field(default_factory=dict)

    @property
    def is_signed_in(self) -> bool:
        return self.user is not None


@dataclass
class SessionStore:
    lifetime: timedelta
    _sessions: dict[str, Session] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def create(self) -> tuple[str, Session]:
        session_id = secrets.token_urlsafe(32)
        session = Session(expires_at=datetime.now(UTC) + self.lifetime)
        with self._lock:
            self._remove_expired()
            self._sessions[session_id] = session
        return session_id, session

    def get(self, session_id: str | None) -> Session | None:
        if not session_id:
            return None
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.expires_at <= datetime.now(UTC):
                self._sessions.pop(session_id, None)
                return None
            return session

    def delete(self, session_id: str | None) -> None:
        with self._lock:
            self._sessions.pop(session_id or "", None)

    def _remove_expired(self) -> None:
        now = datetime.now(UTC)
        for session_id in [key for key, session in self._sessions.items() if session.expires_at <= now]:
            del self._sessions[session_id]
