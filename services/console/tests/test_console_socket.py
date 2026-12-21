"""The console page's WebSocket (P003-C01-AC5; design D1, D3, D4 and D6 of console-streamed-output): output as it
comes, a stop as execs of their own with the user's token, the heartbeat, and the log stream's checks, against the fake
API server and a fake exec stream."""

import re
import time
from contextlib import contextmanager

import pytest
from starlette.websockets import WebSocketDisconnect

from console import console_socket
from console import instances as instances_module
from console.instances import CommandResult
from tests.conftest import USER_AKS_TOKEN, sign_in
from tests.test_debug import APP_DIRECTORY, ORDERS_INSTANCE, console_command, serve_orders_api

# The session cookie belongs to the console's host, as for the log stream.
ORDERS_CONSOLE_SOCKET = f"wss://console.example{ORDERS_INSTANCE}/console/socket"
STILL_RUNNING = CommandResult(stdout=b"line 1\n", stderr=b"", exit_code=None, is_timed_out=True)


@contextmanager
def open_console_socket(client):
    """Left as the log tests leave theirs: closing first keeps the test client's race out (see tests.test_logs)."""
    with client.websocket_connect(ORDERS_CONSOLE_SOCKET) as websocket:
        yield websocket
        websocket.close()
        time.sleep(0.3)


def change_token_of_page(client) -> str:
    page = client.get(f"{ORDERS_INSTANCE}/console").text
    return re.search(r'name="change_token" value="([^"]+)"', page).group(1)


def messages_until_outcome(websocket) -> list[dict]:
    messages = []
    while not messages or "outcome" not in messages[-1]:
        messages.append(websocket.receive_json())
    return messages


def test_the_output_arrives_in_order_then_the_outcome(client, api_server, instances):
    serve_orders_api(api_server)
    instances.answer(console_command(APP_DIRECTORY, "for i in 1 2 3; do echo $i; done"), stdout=b"1\n2\n3\n")
    sign_in(client)
    token = change_token_of_page(client)

    with open_console_socket(client) as websocket:
        websocket.send_json({"command": "for i in 1 2 3; do echo $i; done", "change_token": token})
        messages = messages_until_outcome(websocket)

    assert messages == [
        {"output": "1\n", "stream": "stdout"},
        {"output": "2\n", "stream": "stdout"},
        {"output": "3\n", "stream": "stdout"},
        {"outcome": "Exit code 0", "directory": APP_DIRECTORY},
    ]
    assert instances.calls[-1].authorization == f"Bearer {USER_AKS_TOKEN}"


def test_a_streamed_command_is_recorded_and_shown_on_reload(client, api_server, instances):
    serve_orders_api(api_server)
    instances.answer(console_command(APP_DIRECTORY, "cat status.txt"), stdout=b"orders ok\n")
    sign_in(client)
    token = change_token_of_page(client)

    with open_console_socket(client) as websocket:
        websocket.send_json({"command": "cat status.txt", "change_token": token})
        messages_until_outcome(websocket)
    page = client.get(f"{ORDERS_INSTANCE}/console")

    assert "cat status.txt" in page.text
    assert "orders ok" in page.text
    assert "Exit code 0" in page.text


def test_a_cd_moves_the_prompt_without_printing_the_directory(client, api_server, instances):
    serve_orders_api(api_server)
    instances.answer(console_command(APP_DIRECTORY, "cd /tmp"), stdout=b"/tmp\n")
    sign_in(client)
    token = change_token_of_page(client)

    with open_console_socket(client) as websocket:
        websocket.send_json({"command": "cd /tmp", "change_token": token})
        messages = messages_until_outcome(websocket)

    assert messages == [{"outcome": "Exit code 0", "directory": "/tmp"}]


def test_stop_sends_an_interrupt_then_a_kill_to_the_process_group_as_the_user(
    client, api_server, instances, monkeypatch
):
    monkeypatch.setattr(instances_module, "STOP_GRACE_SECONDS", 0.1)
    serve_orders_api(api_server)
    instances.answer_with(console_command(APP_DIRECTORY, "tail -f /tmp/app.log"), STILL_RUNNING)
    instances.is_interrupt_ignored = True
    sign_in(client)
    token = change_token_of_page(client)

    with open_console_socket(client) as websocket:
        websocket.send_json({"command": "tail -f /tmp/app.log", "change_token": token})
        first_line = websocket.receive_json()
        websocket.send_json({"stop": True})
        messages = messages_until_outcome(websocket)

    stops = [call for call in instances.calls if call.argv[2].startswith("kill")]
    assert first_line == {"output": "line 1\n", "stream": "stdout"}
    assert messages[-1] == {"outcome": "Stopped.", "directory": APP_DIRECTORY}
    assert [stop.argv for stop in stops] == [
        ["/bin/sh", "-c", "kill -INT -4242"],
        ["/bin/sh", "-c", "kill -KILL -4242"],
    ]
    assert all(stop.authorization == f"Bearer {USER_AKS_TOKEN}" for stop in stops)


def test_a_silent_command_gets_heartbeats(client, api_server, instances, monkeypatch):
    monkeypatch.setattr(console_socket, "HEARTBEAT_SECONDS", 0.1)
    serve_orders_api(api_server)
    silent = CommandResult(stdout=b"", stderr=b"", exit_code=None, is_timed_out=True)
    instances.answer_with(console_command(APP_DIRECTORY, "sleep 90"), silent)
    sign_in(client)
    token = change_token_of_page(client)

    with open_console_socket(client) as websocket:
        websocket.send_json({"command": "sleep 90", "change_token": token})
        message = websocket.receive_json()
        websocket.send_json({"stop": True})
        messages_until_outcome(websocket)

    assert message == {"heartbeat": True}


def test_a_command_without_the_sessions_change_token_is_not_run(client, api_server, instances):
    serve_orders_api(api_server)
    sign_in(client)

    with client.websocket_connect(ORDERS_CONSOLE_SOCKET) as websocket, pytest.raises(WebSocketDisconnect) as closing:
        websocket.send_json({"command": "rm -rf /home/site/wwwroot", "change_token": "guessed"})
        websocket.receive_json()

    assert closing.value.code == 1008
    assert "expired" in closing.value.reason
    assert instances.calls == []


def test_an_anonymous_console_socket_is_refused(client, api_server, instances):
    serve_orders_api(api_server)

    with pytest.raises(WebSocketDisconnect) as refusal, client.websocket_connect(ORDERS_CONSOLE_SOCKET):
        pass

    assert refusal.value.code == 1008
    assert api_server.requests == []


def test_a_console_socket_opened_by_another_site_is_refused(client, api_server, instances):
    serve_orders_api(api_server)
    sign_in(client)

    other_site = {"Origin": "https://elsewhere.example"}
    with (
        pytest.raises(WebSocketDisconnect) as refusal,
        client.websocket_connect(ORDERS_CONSOLE_SOCKET, headers=other_site),
    ):
        pass

    assert refusal.value.code == 1008
    assert api_server.requests == []


def test_a_reader_without_the_debugger_role_gets_a_closed_socket_with_the_role_needed(client, api_server, instances):
    serve_orders_api(api_server)
    api_server.deny("create", "pods/exec", "orders")
    sign_in(client)

    with client.websocket_connect(ORDERS_CONSOLE_SOCKET) as websocket, pytest.raises(WebSocketDisconnect) as closing:
        websocket.receive_json()

    assert closing.value.code == 4403
    assert "Functions console debugger role" in closing.value.reason
    assert instances.calls == []
