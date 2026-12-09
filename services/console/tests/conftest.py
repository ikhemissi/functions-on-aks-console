import pytest
from fastapi.testclient import TestClient

from console.identity import SignedInUser, SignInError, SignInStart
from console.main import create_app
from console.settings import Settings
from tests.fake_api_server import FakeApiServer

AUTHORIZATION_URL = "https://login.example/authorize?state=fake"
USER_AKS_TOKEN = "aks-token-of-alex"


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
        return USER_AKS_TOKEN


@pytest.fixture
def identity() -> FakeIdentityProvider:
    return FakeIdentityProvider()


@pytest.fixture
def api_server():
    server = FakeApiServer()
    server.start()
    yield server
    server.stop()


@pytest.fixture
def client(identity: FakeIdentityProvider, api_server: FakeApiServer) -> TestClient:
    settings = Settings(
        tenant_id="tenant",
        client_id="client",
        authority_host="https://login.example/",
        federated_token_file="",
        public_url="https://console.example",
        api_server_url=api_server.url,
        api_server_ca_file="",
        app_namespaces=("orders", "invoices", "reports"),
        session_hours=8,
    )
    return TestClient(create_app(settings, identity), base_url="https://console.example", follow_redirects=False)


def sign_in(client: TestClient, return_to: str = "/") -> None:
    client.get(f"/signin?return_to={return_to}")
    client.get("/auth/callback?state=fake&code=fake")
