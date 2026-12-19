from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from console.identity import SignedInUser, SignInError, SignInStart
from console.main import create_app
from console.settings import Settings
from tests.fake_api_server import FakeApiServer
from tests.fake_instances import FakeInstances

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


class FakeClock:
    """The console's clock in tests, moved forward by hand (idle limits)."""

    def __init__(self) -> None:
        self.time = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.time

    def advance(self, duration: timedelta) -> None:
        self.time += duration


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def instances() -> FakeInstances:
    return FakeInstances()


@pytest.fixture
def settings(api_server: FakeApiServer) -> Settings:
    return Settings(
        tenant_id="tenant",
        client_id="client",
        authority_host="https://login.example/",
        federated_token_file="",
        public_url="https://console.example",
        api_server_url=api_server.url,
        api_server_ca_file="",
        app_namespaces=("orders", "invoices", "reports"),
        session_hours=8,
        observability_url="",
    )


def build_client(
    settings: Settings, identity: FakeIdentityProvider, instances: FakeInstances, clock: FakeClock
) -> TestClient:
    app = create_app(settings, identity, run_in_instance=instances.run, clock=clock, open_exec=instances.open_exec)
    return TestClient(app, base_url="https://console.example", follow_redirects=False)


@pytest.fixture
def client(
    settings: Settings, identity: FakeIdentityProvider, instances: FakeInstances, clock: FakeClock
) -> TestClient:
    return build_client(settings, identity, instances, clock)


def sign_in(client: TestClient, return_to: str = "/") -> None:
    client.get(f"/signin?return_to={return_to}")
    client.get("/auth/callback?state=fake&code=fake")
