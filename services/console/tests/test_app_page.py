"""The app page: an app's instances and what scales it (P001-C03-AC1, AC2, AC4), against a fake API server."""

import re
from dataclasses import replace
from datetime import timedelta

from console.settings import observability_link
from tests.conftest import build_client, sign_in
from tests.fake_api_server import deployment, not_found, pod, pod_list, scaled_object, scaled_object_list


def deployment_path(namespace: str, name: str) -> str:
    return f"/apis/apps/v1/namespaces/{namespace}/deployments/{name}"


def pods_path(namespace: str) -> str:
    return f"/api/v1/namespaces/{namespace}/pods"


def scaled_objects_path(namespace: str) -> str:
    return f"/apis/keda.sh/v1alpha1/namespaces/{namespace}/scaledobjects"


def table_rows(html: str) -> list[tuple[str, ...]]:
    """The text of each cell of the instances table's rows, without the tools menu at the end of each row."""
    table = html.split('<div class="instances-table"', 1)[1].split("</table>", 1)[0]
    rows = re.findall(r"<tr>(.*?)</tr>", table, re.DOTALL)
    cells = [re.findall(r'<td(?! class="row-tools")[^>]*>(.*?)</td>', row, re.DOTALL) for row in rows]
    return [tuple(re.sub(r"<[^>]+>", "", cell).strip() for cell in row) for row in cells if row]


def serve_orders_api_with_two_instances(api_server) -> None:
    api_server.respond(deployment_path("orders", "orders-api"), 200, deployment("orders", "orders-api", desired=2))
    first = pod("orders", "orders-api", "orders-api-a", node="aks-system-0", age=timedelta(minutes=5))
    second = pod("orders", "orders-api", "orders-api-b", node="aks-system-1", restarts=3, age=timedelta(hours=3))
    api_server.respond(pods_path("orders"), 200, pod_list(first, second))


def test_each_instance_shows_its_state_age_restarts_and_node(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    assert response.status_code == 200
    assert table_rows(response.text) == [
        ("orders-api-a", "Ready", "5 min", "0", "aks-system-0"),
        ("orders-api-b", "Ready", "3 h", "3", "aks-system-1"),
    ]


def test_an_instance_waiting_for_a_node_says_why(client, api_server):
    api_server.respond(deployment_path("orders", "orders-api"), 200, deployment("orders", "orders-api", desired=1))
    waiting = pod("orders", "orders-api", "orders-api-c", is_ready=False, node=None, age=timedelta(minutes=2))
    waiting["status"]["conditions"].append(
        {
            "type": "PodScheduled",
            "status": "False",
            "reason": "Unschedulable",
            "message": "0/2 nodes are available: 2 Insufficient cpu. preemption: 0/2 nodes are available.",
        }
    )
    api_server.respond(pods_path("orders"), 200, pod_list(waiting))
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    assert table_rows(response.text) == [
        ("orders-api-c", "Starting", "2 min", "0", "not placed on a node yet: no node has enough free CPU"),
    ]


def test_an_app_scaled_by_a_queue_shows_its_trigger_bounds_and_instance_count(client, api_server):
    worker = deployment("invoices", "invoice-worker", desired=1)
    api_server.respond(deployment_path("invoices", "invoice-worker"), 200, worker)
    api_server.respond(pods_path("invoices"), 200, pod_list(pod("invoices", "invoice-worker", "invoice-worker-a")))
    queue_scaler = scaled_object("invoices", "invoice-worker", trigger_type="azure-queue", minimum=0, maximum=10)
    api_server.respond(scaled_objects_path("invoices"), 200, scaled_object_list(queue_scaler))
    sign_in(client)

    response = client.get("/apps/invoices/invoice-worker")

    assert "<tr><th>Scaled by</th><td>Storage queue</td></tr>" in response.text
    assert "<tr><th>Minimum instances</th><td>0</td></tr>" in response.text
    assert "<tr><th>Maximum instances</th><td>10</td></tr>" in response.text
    assert "<tr><th>Current instances</th><td>1</td></tr>" in response.text
    assert "Fixed number of instances" not in response.text


def test_an_app_without_keda_shows_a_fixed_number_of_instances(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    api_server.respond(scaled_objects_path("orders"), 200, scaled_object_list())
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    assert "Fixed number of instances: 2" in response.text
    assert "Scaled by" not in response.text


def test_a_reader_of_one_namespace_opens_an_app_page_with_namespaced_reads_only(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    assert response.status_code == 200
    assert all("/namespaces/orders/" in request["path"] for request in api_server.requests)


def test_a_user_without_access_to_the_namespace_sees_the_no_access_page(client, api_server):
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    assert response.status_code == 403
    assert "You have no access to Function apps on this cluster" in response.text


def test_a_deployment_that_is_not_a_function_app_has_no_app_page(client, api_server):
    database = deployment("orders", "orders-db", is_labelled=False)
    api_server.respond(deployment_path("orders", "orders-db"), 200, database)
    sign_in(client)

    response = client.get("/apps/orders/orders-db")

    assert response.status_code == 404
    assert "No Function app named orders-db" in response.text


def test_an_unknown_app_has_no_app_page(client, api_server):
    api_server.respond(deployment_path("orders", "orders-gone"), 404, not_found())
    sign_in(client)

    response = client.get("/apps/orders/orders-gone")

    assert response.status_code == 404


def test_the_app_page_links_to_its_observability_view_with_its_namespace_and_name(
    settings, identity, instances, clock, api_server
):
    workbook = "https://portal.example/workbook?namespace={namespace}&app={app}"
    client = build_client(replace(settings, observability_url=workbook), identity, instances, clock)
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    expected_link = (
        '<a href="https://portal.example/workbook?namespace=orders&amp;app=orders-api" '
        'target="_blank" rel="noopener">Usage, errors and cost</a>'
    )
    assert expected_link in response.text


def test_the_observability_link_url_encodes_the_namespace_and_name():
    workbook = "https://portal.example/workbook?namespace={namespace}&app={app}"

    link = observability_link(workbook, "team a", "orders/api&x")

    assert link == "https://portal.example/workbook?namespace=team%20a&app=orders%2Fapi%26x"


def test_no_observability_link_when_the_setting_is_empty(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    assert response.status_code == 200
    assert "Usage, errors and cost" not in response.text


def test_the_overview_lists_the_functions_declared_on_the_deployment(client, api_server):
    declared = {"functions-console/functions": "create_order: HTTP POST /api/orders\nnot a function line\n"}
    orders_api = deployment("orders", "orders-api", annotations=declared)
    api_server.respond(deployment_path("orders", "orders-api"), 200, orders_api)
    api_server.respond(pods_path("orders"), 200, pod_list())
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    functions_card = response.text.split("<h2>Functions</h2>", 1)[1].split("</table>", 1)[0]
    rows = re.findall(r'<tr><td class="mono">([^<]+)</td><td>([^<]+)</td></tr>', functions_card)
    assert rows == [("create_order", "HTTP POST /api/orders")]


def test_an_app_without_declared_functions_says_how_to_declare_them(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    assert "Its functions are not declared. To list them here" in response.text
    assert "functions-console/functions: |" in response.text
