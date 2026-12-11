"""The WebSocket that carries an app's live logs to the browser (P001-C04-AC1, AC2, AC4). It serves only a signed-in
user, on a page of the console itself, follows the app with that user's token (ADR-0002), and closes the streams to the
cluster as soon as the browser leaves."""

import asyncio
from dataclasses import asdict
from urllib.parse import urlparse

from fastapi import WebSocket
from starlette.websockets import WebSocketState

from console import auth, cluster, logs
from console.cluster import AppNotFoundError, NoAccessError
from console.identity import SignInError

CLOSE_POLICY_VIOLATION = 1008
CLOSE_SERVER_ERROR = 1011
CLOSE_NO_ACCESS = 4403
CLOSE_APP_NOT_FOUND = 4404


async def serve_app_logs(websocket: WebSocket, namespace: str, name: str) -> None:
    settings = websocket.app.state.settings
    identity = websocket.app.state.identity
    user = auth.signed_in_user(websocket)
    if user is None or not is_from_console_page(websocket, settings.public_url):
        # Refused before the handshake completes: the browser gets no stream (no anonymous stream, decision D26).
        await websocket.close(code=CLOSE_POLICY_VIOLATION)
        return

    def open_api_client():
        # A new client, with the user's current token, for every request: a stream can outlive one token.
        return cluster.api_client_for(settings, identity.aks_token(user.account_id))

    await websocket.accept()
    try:
        deployment = await asyncio.to_thread(read_app, open_api_client, namespace, name)
    except NoAccessError:
        await websocket.close(code=CLOSE_NO_ACCESS, reason="You have no access to this app's logs.")
        return
    except AppNotFoundError:
        await websocket.close(code=CLOSE_APP_NOT_FOUND, reason=f"No Function app named {name} in {namespace}.")
        return
    except SignInError:
        await websocket.close(code=CLOSE_POLICY_VIOLATION, reason="Your session has ended; sign in again.")
        return
    await stream_until_either_side_stops(websocket, open_api_client, deployment)


def is_from_console_page(websocket: WebSocket, public_url: str) -> bool:
    """Browsers send cookies with a WebSocket opened by any site; its Origin tells whether a console page opened it."""
    origin = websocket.headers.get("origin")
    if origin is None:
        return True
    console_url = urlparse(public_url)
    return origin == f"{console_url.scheme}://{console_url.netloc}"


def read_app(open_api_client, namespace: str, name: str):
    with open_api_client() as api_client:
        return cluster.read_labelled_deployment(api_client, namespace, name)


async def stream_until_either_side_stops(websocket: WebSocket, open_api_client, deployment) -> None:
    lines: asyncio.Queue[logs.LogLine] = asyncio.Queue()
    stream = logs.AppLogStream(open_api_client, deployment, on_line=thread_safe_putter(lines))
    tasks = [
        asyncio.create_task(send_lines(websocket, lines)),
        asyncio.create_task(join_new_instances_periodically(stream, lines)),
        asyncio.create_task(wait_until_browser_leaves(websocket)),
    ]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        # Nothing awaited here: when the server cancels this handler (shutdown, or a test client leaving), an await in
        # a cancelled scope would raise again and let the cancellation escape. The cancelled tasks end on their own.
        stream.close()
        for task in tasks:
            task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await close_if_open(websocket, CLOSE_SERVER_ERROR, "The log stream stopped; reload the page to stream again.")


def thread_safe_putter(lines: asyncio.Queue):
    """The follower threads hand lines to the event loop that owns the queue."""
    loop = asyncio.get_running_loop()

    def put(line: logs.LogLine) -> None:
        try:
            loop.call_soon_threadsafe(lines.put_nowait, line)
        except RuntimeError:
            # The loop has closed: the WebSocket is gone and the stream is closing.
            return

    return put


async def send_lines(websocket: WebSocket, lines: asyncio.Queue) -> None:
    """The only task that writes to the WebSocket: log lines, and the instance counts put on the same queue."""
    while True:
        message = await lines.get()
        await websocket.send_json(message if isinstance(message, dict) else asdict(message))


async def join_new_instances_periodically(stream: logs.AppLogStream, lines: asyncio.Queue) -> None:
    instance_count = None
    while True:
        latest_count = await asyncio.to_thread(stream.join_new_instances)
        if latest_count != instance_count:
            # The page says when there is nothing to stream, e.g. an app scaled to zero by KEDA.
            lines.put_nowait({"instances": latest_count})
            instance_count = latest_count
        await asyncio.sleep(logs.RELIST_SECONDS)


async def wait_until_browser_leaves(websocket: WebSocket) -> None:
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return


async def close_if_open(websocket: WebSocket, code: int, reason: str) -> None:
    """Closes from the console's side when the cluster ended the stream; nothing to do when the browser left."""
    if websocket.client_state != WebSocketState.CONNECTED:
        return
    if websocket.application_state != WebSocketState.CONNECTED:
        return
    await websocket.close(code=code, reason=reason)
