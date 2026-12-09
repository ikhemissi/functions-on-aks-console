"""Signing users in with Entra ID and getting AKS API tokens on their behalf (ADR-0002). The console proves it is its
app registration with the federated token of its Kubernetes service account: no client secret.

Routes depend on the IdentityProvider protocol, so that tests replace MSAL with a fake.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import msal

from console.settings import AKS_API_SCOPE, Settings


class SignInError(Exception):
    """Entra refused the sign-in or a token; the message is safe to show to the user."""


@dataclass(frozen=True)
class SignedInUser:
    account_id: str
    name: str
    username: str


@dataclass(frozen=True)
class SignInStart:
    authorization_url: str
    flow: dict


class IdentityProvider(Protocol):
    def start_sign_in(self) -> SignInStart: ...

    def finish_sign_in(self, flow: dict, query: dict[str, str]) -> SignedInUser: ...

    def aks_token(self, account_id: str) -> str: ...


class MsalIdentityProvider:
    """One MSAL application and token cache for the console (one replica): accounts are kept per signed-in user."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        federated_token_file = Path(settings.federated_token_file)
        self._app = msal.ConfidentialClientApplication(
            client_id=settings.client_id,
            authority=settings.authority,
            # A callable, so that MSAL reads the projected token again when it is renewed.
            client_credential={"client_assertion": federated_token_file.read_text},
        )

    def start_sign_in(self) -> SignInStart:
        flow = self._app.initiate_auth_code_flow(
            scopes=[self._settings.console_scope], redirect_uri=self._settings.redirect_uri
        )
        return SignInStart(authorization_url=flow["auth_uri"], flow=flow)

    def finish_sign_in(self, flow: dict, query: dict[str, str]) -> SignedInUser:
        result = self._app.acquire_token_by_auth_code_flow(flow, query)
        if "error" in result:
            raise SignInError(result.get("error_description") or result["error"])
        claims = result["id_token_claims"]
        account_id = f"{claims['oid']}.{claims['tid']}"
        return SignedInUser(account_id=account_id, name=claims.get("name", ""), username=claims["preferred_username"])

    def aks_token(self, account_id: str) -> str:
        user_token = self._console_token(account_id)
        result = self._app.acquire_token_on_behalf_of(user_assertion=user_token, scopes=[AKS_API_SCOPE])
        if "error" in result:
            raise SignInError(result.get("error_description") or result["error"])
        return result["access_token"]

    def _console_token(self, account_id: str) -> str:
        """The user's token for the console's own scope, refreshed from MSAL's cache when it has expired."""
        accounts = [candidate for candidate in self._app.get_accounts() if candidate["home_account_id"] == account_id]
        if not accounts:
            raise SignInError("your session has ended; sign in again")
        result = self._app.acquire_token_silent([self._settings.console_scope], account=accounts[0])
        if not result or "access_token" not in result:
            raise SignInError("your session has ended; sign in again")
        return result["access_token"]
