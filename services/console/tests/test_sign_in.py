"""Sign-in behaviour (P001-C01-AC1), against a fake identity provider: no Entra, no cluster."""

import pytest
from fastapi.testclient import TestClient

from console.identity import SignedInUser, SignInError, SignInStart
from console.main import create_app
from console.sessions import COOKIE_NAME
from console.settings import Settings

AUTHORIZATION_URL = "https://login.example/authorize?state=fake"


class FakeIdentityProvider:
    def __init__(self) -> None:
        self.should_refuse_sign_in = False

    def start_sign_in(self) -> SignInStart:
        return SignInStart(authorization_url=AUTHORIZATION_URL, flow={"state": "fake"})

    def finish_sign_in(self, flow: dict, query: dict[str, str]) -> SignedInUser:
        if self.should_refuse_sign_in or query.get("state") != flow["state"]:
            raise SignInError("the sign-in was refused")
        return SignedInUser(account_id="user-1.tenant", name="Alex Developer", username="alex@tailwind.example")

    def aks_token(self, account_id: str) -> str:
        return "fake-aks-token"


@pytest.fixture
def identity() -> FakeIdentityProvider:
    return FakeIdentityProvider()


@pytest.fixture
def client(identity: FakeIdentityProvider) -> TestClient:
    settings = Settings(
        tenant_id="tenant",
        client_id="client",
        authority_host="https://login.example/",
        federated_token_file="",
        public_url="https://console.example",
        api_server_url="https://kubernetes.example",
        session_hours=8,
    )
    return TestClient(create_app(settings, identity), base_url="https://console.example", follow_redirects=False)


def sign_in(client: TestClient, return_to: str = "/") -> None:
    client.get(f"/signin?return_to={return_to}")
    client.get("/auth/callback?state=fake&code=fake")


def test_an_anonymous_visitor_is_sent_to_sign_in_with_the_page_they_asked_for(client):
    response = client.get("/")

    assert response.status_code == 302
    assert response.headers["location"] == "/signin?return_to=/"


def test_sign_in_redirects_to_entra_and_sets_a_session_cookie_without_a_token(client):
    response = client.get("/signin")

    assert response.headers["location"] == AUTHORIZATION_URL
    cookie = response.cookies[COOKIE_NAME]
    assert len(cookie) >= 40
    assert "token" not in cookie
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "secure" in response.headers["set-cookie"].lower()


def test_after_sign_in_the_user_returns_to_the_page_they_asked_for_and_is_named(client):
    client.get("/signin?return_to=/apps")

    callback = client.get("/auth/callback?state=fake&code=fake")
    home = client.get("/")

    assert callback.headers["location"] == "/apps"
    assert "alex@tailwind.example" in home.text


def test_a_refused_sign_in_shows_the_reason_and_no_page(client, identity):
    identity.should_refuse_sign_in = True
    client.get("/signin")

    response = client.get("/auth/callback?state=fake&code=fake")

    assert response.status_code == 401
    assert "the sign-in was refused" in response.text
    assert client.get("/").status_code == 302


def test_sign_in_never_returns_to_another_site(client):
    client.get("/signin?return_to=//evil.example/")

    callback = client.get("/auth/callback?state=fake&code=fake")

    assert callback.headers["location"] == "/"


def test_sign_out_ends_the_session(client):
    sign_in(client)

    client.get("/signout")

    assert client.get("/").status_code == 302


def test_the_health_endpoint_needs_no_sign_in(client):
    assert client.get("/healthz").text == "ok"
