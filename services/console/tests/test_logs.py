"""Live and previous logs of an app's instances (P001-C04-AC1 to AC4), against a fake API server that serves pod logs."""

import re
import time
from contextlib import contextmanager

import pytest
from starlette.websockets import WebSocketDisconnect

from console import logs
from tests.conftest import USER_AKS_TOKEN, sign_in
from tests.fake_api_server import LOG_TIME, deployment, pod, pod_list

ORDERS_API_LOGS = "/apps/orders/orders-api/logs"
# The test client opens WebSockets on its own host unless given one; the session cookie belongs to the console's.
ORDERS_API_LOG_STREAM = f"wss://console.example{ORDERS_API_LOGS}"


def deployment_path(namespace: str, name: str) -> str:
    return f"/apis/apps/v1/namespaces/{namespace}/deployments/{name}"


def pods_path(namespace: str) -> str:
    return f"/api/v1/namespaces/{namespace}/pods"


def serve_orders_api(api_server, *pods: dict) -> None:
    api_server.respond(deployment_path("orders", "orders-api"), 200, deployment("orders", "orders-api"))
    api_server.respond(pods_path("orders"), 200, pod_list(*pods))


@contextmanager
def open_log_stream(client, path: str = ORDERS_API_LOG_STREAM):
    """A log WebSocket that the test leaves as a browser does: Starlette's test client sends the disconnect and cancels
    the app in the same instant, a race a real server does not have; closing first and letting the console finish its
    clean-up keeps that race out of the tests."""
    with client.websocket_connect(path) as websocket:
        yield websocket
        websocket.close()
        time.sleep(0.3)


def receive_line(websocket) -> dict:
    """The next log line, skipping the instance counts the console also sends."""
    while True:
        message = websocket.receive_json()
        if "instances" not in message:
            return message


def wait_until(condition, timeout_seconds: float = 5) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return False


def previous_log_shown(html: str) -> list[str]:
    match = re.search(r'<pre id="previous-log">(.*?)</pre>', html, re.DOTALL)
    return match.group(1).splitlines() if match else []


def test_lines_of_two_instances_arrive_through_the_websocket_tagged_with_their_instance(client, api_server):
    serve_orders_api(
        api_server, pod("orders", "orders-api", "orders-api-a"), pod("orders", "orders-api", "orders-api-b")
    )
    api_server.serve_log("orders", "orders-api-a", ["order 1 accepted"])
    api_server.serve_log("orders", "orders-api-b", ["order 2 accepted"])
    sign_in(client)

    with open_log_stream(client) as websocket:
        received = [receive_line(websocket), receive_line(websocket)]

    assert sorted(received, key=lambda line: line["instance"]) == [
        {"instance": "orders-api-a", "time": LOG_TIME, "text": "order 1 accepted"},
        {"instance": "orders-api-b", "time": LOG_TIME, "text": "order 2 accepted"},
    ]


def test_an_instance_added_during_the_stream_joins_it(client, api_server, monkeypatch):
    monkeypatch.setattr(logs, "RELIST_SECONDS", 0.1)
    first = pod("orders", "orders-api", "orders-api-a")
    serve_orders_api(api_server, first)
    api_server.serve_log("orders", "orders-api-a", ["order 1 accepted"])
    sign_in(client)

    with open_log_stream(client) as websocket:
        first_line = receive_line(websocket)
        api_server.serve_log("orders", "orders-api-c", ["order 3 accepted"])
        serve_orders_api(api_server, first, pod("orders", "orders-api", "orders-api-c"))
        joined_line = receive_line(websocket)

    assert first_line["instance"] == "orders-api-a"
    assert joined_line == {"instance": "orders-api-c", "time": LOG_TIME, "text": "order 3 accepted"}


def test_the_stream_opens_on_the_last_lines_and_a_joining_instance_from_its_first_line(client, api_server, monkeypatch):
    monkeypatch.setattr(logs, "RELIST_SECONDS", 0.1)
    first = pod("orders", "orders-api", "orders-api-a")
    serve_orders_api(api_server, first)
    api_server.serve_log("orders", "orders-api-a", ["order 1 accepted"])
    sign_in(client)

    with open_log_stream(client) as websocket:
        receive_line(websocket)
        api_server.serve_log("orders", "orders-api-c", ["order 3 accepted"])
        serve_orders_api(api_server, first, pod("orders", "orders-api", "orders-api-c"))
        receive_line(websocket)

    queries = {request["path"].split("/")[-2]: request["query"] for request in api_server.log_requests()}
    assert f"tailLines={logs.OPENING_TAIL_LINES}" in queries["orders-api-a"]
    assert "tailLines" not in queries["orders-api-c"]


def test_an_app_without_instances_says_so_instead_of_an_empty_stream(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    with open_log_stream(client) as websocket:
        message = websocket.receive_json()

    assert message == {"instances": 0}


def test_the_count_of_followed_instances_is_sent_when_it_changes(client, api_server, monkeypatch):
    monkeypatch.setattr(logs, "RELIST_SECONDS", 0.1)
    serve_orders_api(api_server)
    sign_in(client)

    with open_log_stream(client) as websocket:
        first_count = websocket.receive_json()
        api_server.serve_log("orders", "orders-api-a", ["order 1 accepted"])
        serve_orders_api(api_server, pod("orders", "orders-api", "orders-api-a"))
        later_messages = [websocket.receive_json(), websocket.receive_json()]

    assert first_count == {"instances": 0}
    assert {"instances": 1} in later_messages


def test_closing_the_websocket_ends_the_consoles_requests_to_the_cluster(client, api_server):
    serve_orders_api(
        api_server, pod("orders", "orders-api", "orders-api-a"), pod("orders", "orders-api", "orders-api-b")
    )
    api_server.serve_log("orders", "orders-api-a", ["order 1 accepted"])
    api_server.serve_log("orders", "orders-api-b", ["order 2 accepted"])
    sign_in(client)

    with open_log_stream(client) as websocket:
        receive_line(websocket)
        receive_line(websocket)
        assert wait_until(lambda: api_server.open_log_streams == 2)

    # P001-C04-AC4 allows 30 seconds; the console closes its streams as soon as the browser leaves.
    assert api_server.wait_until_no_log_stream_is_open(timeout_seconds=5)


def test_an_anonymous_websocket_is_refused(client, api_server):
    serve_orders_api(api_server, pod("orders", "orders-api", "orders-api-a"))
    api_server.serve_log("orders", "orders-api-a", ["order 1 accepted"])

    with pytest.raises(WebSocketDisconnect) as refusal, client.websocket_connect(ORDERS_API_LOG_STREAM):
        pass

    assert refusal.value.code == 1008
    assert api_server.requests == []


def test_a_websocket_opened_by_another_site_is_refused(client, api_server):
    serve_orders_api(api_server, pod("orders", "orders-api", "orders-api-a"))
    sign_in(client)

    other_site = {"Origin": "https://elsewhere.example"}
    with (
        pytest.raises(WebSocketDisconnect) as refusal,
        client.websocket_connect(ORDERS_API_LOG_STREAM, headers=other_site),
    ):
        pass

    assert refusal.value.code == 1008
    assert api_server.requests == []


def test_a_user_without_access_to_the_namespace_gets_a_closed_stream_with_the_reason(client, api_server):
    sign_in(client)

    with client.websocket_connect(ORDERS_API_LOG_STREAM) as websocket, pytest.raises(WebSocketDisconnect) as closing:
        websocket.receive_json()

    assert closing.value.code == 4403
    assert "no access" in closing.value.reason


def test_every_log_request_carries_the_users_token(client, api_server):
    restarted = pod("orders", "orders-api", "orders-api-a", restarts=1)
    serve_orders_api(api_server, restarted, pod("orders", "orders-api", "orders-api-b"))
    api_server.serve_log("orders", "orders-api-a", ["order 1 accepted"], previous_lines=["order 0 failed"])
    api_server.serve_log("orders", "orders-api-b", ["order 2 accepted"])
    sign_in(client)

    with open_log_stream(client) as websocket:
        receive_line(websocket)
        receive_line(websocket)
    client.get("/apps/orders/orders-api/instances/orders-api-a/previous-logs")

    log_requests = api_server.log_requests()
    assert len(log_requests) == 3
    assert {request["authorization"] for request in api_server.requests} == {"Bearer " + USER_AKS_TOKEN}


def test_the_previous_logs_of_a_restarted_instance_are_its_last_500_lines(client, api_server):
    serve_orders_api(api_server, pod("orders", "orders-api", "orders-api-a", restarts=2))
    crashed_run = [f"order {number} processed" for number in range(1, 601)]
    api_server.serve_log("orders", "orders-api-a", ["starting"], previous_lines=crashed_run)
    sign_in(client)

    response = client.get("/apps/orders/orders-api/instances/orders-api-a/previous-logs")

    shown = previous_log_shown(response.text)
    assert response.status_code == 200
    assert len(shown) == 500
    assert shown[0] == f"{LOG_TIME} order 101 processed"
    assert shown[-1] == f"{LOG_TIME} order 600 processed"
    assert "previous=true" in api_server.log_requests()[0]["query"]


def test_an_instance_that_has_not_restarted_has_no_previous_logs(client, api_server):
    serve_orders_api(api_server, pod("orders", "orders-api", "orders-api-a"))
    api_server.serve_log("orders", "orders-api-a", ["starting"])
    sign_in(client)

    response = client.get("/apps/orders/orders-api/instances/orders-api-a/previous-logs")

    assert response.status_code == 200
    assert "This instance has not restarted: it has no previous logs." in response.text


def test_the_previous_logs_of_an_instance_of_another_app_are_not_shown(client, api_server):
    serve_orders_api(api_server, pod("orders", "orders-api", "orders-api-a"))
    api_server.serve_log("orders", "orders-db-0", ["checkpoint"], previous_lines=["shutting down"])
    sign_in(client)

    response = client.get("/apps/orders/orders-api/instances/orders-db-0/previous-logs")

    assert response.status_code == 404
    assert api_server.log_requests() == []


def test_the_app_page_links_to_the_log_stream_and_to_the_previous_logs_of_restarted_instances(client, api_server):
    restarted = pod("orders", "orders-api", "orders-api-a", restarts=1)
    serve_orders_api(api_server, restarted, pod("orders", "orders-api", "orders-api-b"))
    sign_in(client)

    response = client.get("/apps/orders/orders-api")

    assert f'href="{ORDERS_API_LOGS}"' in response.text
    assert 'href="/apps/orders/orders-api/instances/orders-api-a/previous-logs"' in response.text
    assert "orders-api-b/previous-logs" not in response.text


def test_the_log_page_requires_sign_in(client, api_server):
    response = client.get(ORDERS_API_LOGS)

    assert response.status_code == 302
    assert response.headers["location"].startswith("/signin")
