"""What the console shows depends only on the user's own rights (P001-C01-AC2, AC3, AC4), against a fake API server."""

from tests.conftest import USER_AKS_TOKEN, sign_in
from tests.fake_api_server import deployment_list, pod_list

ALL_DEPLOYMENTS = "/apis/apps/v1/deployments"


def namespace_deployments(namespace: str) -> str:
    return f"/apis/apps/v1/namespaces/{namespace}/deployments"


def namespace_pods(namespace: str) -> str:
    return f"/api/v1/namespaces/{namespace}/pods"


def test_a_user_without_any_role_sees_an_explanation_not_an_error(client, api_server):
    sign_in(client)

    response = client.get("/")

    assert response.status_code == 200
    assert "You have no access to Function apps on this cluster; ask your platform team" in response.text


def test_a_reader_of_one_namespace_sees_only_the_apps_of_that_namespace(client, api_server):
    api_server.respond(namespace_deployments("orders"), 200, deployment_list(("orders", "orders-api")))
    api_server.respond(namespace_pods("orders"), 200, pod_list())
    sign_in(client)

    response = client.get("/")

    assert "orders-api" in response.text
    assert "invoice-worker" not in response.text


def test_a_cluster_wide_reader_sees_every_function_app(client, api_server):
    apps = deployment_list(("invoices", "invoice-worker"), ("orders", "orders-api"), ("reports", "nightly-report"))
    api_server.respond(ALL_DEPLOYMENTS, 200, apps)
    for namespace in ("invoices", "orders", "reports"):
        api_server.respond(namespace_pods(namespace), 200, pod_list())
    sign_in(client)

    response = client.get("/")

    for name in ("orders-api", "invoice-worker", "nightly-report"):
        assert name in response.text
    deployment_reads = [request["path"] for request in api_server.requests if request["path"].endswith("/deployments")]
    assert deployment_reads == [ALL_DEPLOYMENTS]


def test_every_call_to_the_cluster_carries_the_users_own_token_and_the_app_label(client, api_server):
    sign_in(client)

    client.get("/")

    assert api_server.requests
    for request in api_server.requests:
        assert request["authorization"] == f"Bearer {USER_AKS_TOKEN}"
        assert "labelSelector=functions-console/app" in request["query"]
