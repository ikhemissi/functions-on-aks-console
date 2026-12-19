"""The app list: Function apps found by their label, each with its image tag, instances and a plain-word status
(P001-C02-AC1 to AC4, design decision D7), against a fake API server."""

import re
from datetime import timedelta

from tests.conftest import sign_in
from tests.fake_api_server import deployment, object_list, pod, pod_list, scaled_object, scaled_object_list

ALL_DEPLOYMENTS = "/apis/apps/v1/deployments"


def pods_path(namespace: str) -> str:
    return f"/api/v1/namespaces/{namespace}/pods"


def scaled_objects_path(namespace: str) -> str:
    return f"/apis/keda.sh/v1alpha1/namespaces/{namespace}/scaledobjects"


def serve_apps(api_server, *deployments: dict) -> None:
    api_server.respond(ALL_DEPLOYMENTS, 200, object_list("DeploymentList", "apps/v1", list(deployments)))


def status_rows(html: str) -> list[tuple[str, str]]:
    """(status, app name) for each row of the list, in the order shown; the status is the text of its chip."""
    name_cell = r'<td><a href="[^"]+">([^<]+)</a></td>'
    status_cell = r'<td><span class="chip [^"]+"><span class="dot"></span>([^<]+)</span>'
    rows = re.findall(name_cell + r"\s*" + status_cell, html)
    return [(status, name) for name, status in rows]


def test_running_apps_show_their_image_tag_and_ready_over_desired_instances(client, api_server):
    serve_apps(api_server, deployment("orders", "orders-api", desired=2, image="registry.example/orders-api:2026.12.1"))
    api_server.respond(pods_path("orders"), 200, pod_list(pod("orders", "orders-api", "orders-api-a")))
    sign_in(client)

    response = client.get("/")

    assert status_rows(response.text) == [("Running", "orders-api")]
    assert "<td>2026.12.1</td>" in response.text
    assert "<td>2 / 2</td>" in response.text


def test_an_app_scaled_to_zero_by_keda_is_idle_not_an_error(client, api_server):
    serve_apps(api_server, deployment("invoices", "invoice-worker", desired=0))
    api_server.respond(pods_path("invoices"), 200, pod_list())
    api_server.respond(
        scaled_objects_path("invoices"), 200, scaled_object_list(scaled_object("invoices", "invoice-worker"))
    )
    sign_in(client)

    response = client.get("/")

    assert status_rows(response.text) == [("Idle (scaled to zero)", "invoice-worker")]


def test_an_app_with_instances_not_yet_ready_is_starting(client, api_server):
    serve_apps(api_server, deployment("orders", "orders-api", desired=1, ready=0))
    young_pod = pod("orders", "orders-api", "orders-api-a", is_ready=False, age=timedelta(seconds=30))
    api_server.respond(pods_path("orders"), 200, pod_list(young_pod))
    sign_in(client)

    response = client.get("/")

    assert status_rows(response.text) == [("Starting", "orders-api")]


def test_an_app_whose_image_cannot_be_pulled_is_failing_with_image_not_found(client, api_server):
    serve_apps(api_server, deployment("orders", "orders-api", desired=1, ready=0))
    waiting_pod = pod("orders", "orders-api", "orders-api-a", is_ready=False, waiting_reason="ImagePullBackOff")
    api_server.respond(pods_path("orders"), 200, pod_list(waiting_pod))
    sign_in(client)

    response = client.get("/")

    assert status_rows(response.text) == [("Failing (image not found)", "orders-api")]


def test_an_app_in_a_crash_loop_is_failing_with_a_plain_reason(client, api_server):
    serve_apps(api_server, deployment("orders", "orders-api", desired=1, ready=0))
    crashing_pod = pod("orders", "orders-api", "orders-api-a", is_ready=False, waiting_reason="CrashLoopBackOff")
    api_server.respond(pods_path("orders"), 200, pod_list(crashing_pod))
    sign_in(client)

    response = client.get("/")

    assert status_rows(response.text) == [("Failing (keeps crashing after it starts)", "orders-api")]


def test_an_app_not_ready_after_two_minutes_is_failing(client, api_server):
    serve_apps(api_server, deployment("orders", "orders-api", desired=1, ready=0))
    stuck_pod = pod("orders", "orders-api", "orders-api-a", is_ready=False, age=timedelta(minutes=3))
    api_server.respond(pods_path("orders"), 200, pod_list(stuck_pod))
    sign_in(client)

    response = client.get("/")

    assert status_rows(response.text) == [("Failing (instances not ready after 2 minutes)", "orders-api")]


def test_failing_apps_are_listed_first(client, api_server):
    serve_apps(
        api_server,
        deployment("invoices", "invoice-worker"),
        deployment("reports", "nightly-report", desired=1, ready=0),
    )
    api_server.respond(pods_path("invoices"), 200, pod_list(pod("invoices", "invoice-worker", "invoice-worker-a")))
    failing_pod = pod("reports", "nightly-report", "nightly-report-a", is_ready=False, waiting_reason="ErrImagePull")
    api_server.respond(pods_path("reports"), 200, pod_list(failing_pod))
    sign_in(client)

    response = client.get("/")

    assert status_rows(response.text) == [
        ("Failing (image not found)", "nightly-report"),
        ("Running", "invoice-worker"),
    ]


def test_a_deployment_without_the_app_label_is_not_listed(client, api_server):
    serve_apps(api_server, deployment("orders", "orders-api"), deployment("orders", "orders-db", is_labelled=False))
    api_server.respond(pods_path("orders"), 200, pod_list())
    sign_in(client)

    response = client.get("/")

    assert status_rows(response.text) == [("Running", "orders-api")]
    assert "orders-db" not in response.text


def trigger_cells(html: str) -> dict[str, str]:
    """The text of the Trigger column, by app name."""
    rows = re.findall(r'<td><a href="[^"]+">([^<]+)</a></td>.*?</td>\s*<td[^>]*>([^<]*)</td>', html, re.DOTALL)
    return dict(rows)


def test_each_app_shows_its_declared_trigger_else_its_keda_scaler_else_not_declared(client, api_server):
    declared = {"functions-console/functions": "create_order: HTTP POST /api/orders\n"}
    serve_apps(
        api_server,
        deployment("orders", "orders-api", annotations=declared),
        deployment("invoices", "invoice-worker"),
        deployment("reports", "nightly-report"),
    )
    for namespace in ["orders", "invoices", "reports"]:
        api_server.respond(pods_path(namespace), 200, pod_list())
    api_server.respond(
        scaled_objects_path("invoices"), 200, scaled_object_list(scaled_object("invoices", "invoice-worker"))
    )
    sign_in(client)

    response = client.get("/")

    assert trigger_cells(response.text) == {
        "orders-api": "HTTP POST /api/orders",
        "invoice-worker": "Storage queue (KEDA)",
        "nightly-report": "Not declared",
    }
