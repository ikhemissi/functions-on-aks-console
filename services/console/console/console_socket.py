"""The WebSocket of an instance's console page (P003-C01-AC5; design D1, D4 and D6 of console-streamed-output): it runs
the commands typed on the page, one at a time, streams their output as it comes, and stops one on request. It has the
log stream's checks (console.log_socket): a signed-in user, a console page's Origin, the user's token for every exec."""

import asyncio
import codecs
import json
import logging
import threading
from dataclasses import dataclass

from fastapi import WebSocket

from console import auth, shell
from console.debug_routes import HTTP_FORBIDDEN, ConsoleCommand, DebugRefused, debuggable_instance, run_console_command
from console.identity import SignInError
from console.log_socket import (
    CLOSE_APP_NOT_FOUND,
    CLOSE_NO_ACCESS,
    CLOSE_POLICY_VIOLATION,
    close_if_open,
    is_from_console_page,
    thread_safe_putter,
)
from console.sessions import COOKIE_NAME

# The add-on's NGINX closes a connection silent for 60 seconds by default [Inference, design D4]; a heartbeat every
# 20 seconds without output keeps a quiet command (`sleep 90`) followed.
HEARTBEAT_SECONDS = 20
SESSION_ENDED = "Your session has ended; sign in again."
COMMAND_FAILED = "The console could not follow this command (the error is in its log); reload the page."
logger = logging.getLogger(__name__)
PAGE_EXPIRED = "This page has expired; reload it and try again."


@dataclass(frozen=True)
class Closing:
    """Put on the outgoing queue to close the socket from its only writer."""

    code: int
    reason: str


@dataclass(frozen=True)
class ConsoleSocket:
    """The open socket of one console page: where its commands run, and its only queue of outgoing messages."""

    websocket: WebSocket
    namespace: str
    name: str
    pod_name: str
    outgoing: asyncio.Queue


async def serve_instance_console(websocket: WebSocket, namespace: str, name: str, pod_name: str) -> None:
    user = auth.signed_in_user(websocket)
    if user is None or not is_from_console_page(websocket, websocket.app.state.settings.public_url):
        # Refused before the handshake completes, like the log stream (D26).
        await websocket.close(code=CLOSE_POLICY_VIOLATION)
        return
    await websocket.accept()
    refusal = await asyncio.to_thread(refusal_of, websocket, namespace, name, pod_name)
    if refusal is not None:
        await websocket.close(code=refusal.code, reason=refusal.reason)
        return
    socket = ConsoleSocket(websocket, namespace, name, pod_name, asyncio.Queue())
    await serve_until_either_side_stops(socket)


def refusal_of(websocket: WebSocket, namespace: str, name: str, pod_name: str) -> Closing | None:
    """Why the user may not use this instance's console, checked once when the page opens; each command is checked
    again when it runs."""
    try:
        with debuggable_instance(websocket, namespace, name, pod_name):
            return None
    except DebugRefused as error:
        return closing_for(error)
    except SignInError:
        return Closing(CLOSE_POLICY_VIOLATION, SESSION_ENDED)


def closing_for(error: DebugRefused) -> Closing:
    code = CLOSE_NO_ACCESS if error.status_code == HTTP_FORBIDDEN else CLOSE_APP_NOT_FOUND
    return Closing(code, str(error))


async def serve_until_either_side_stops(socket: ConsoleSocket) -> None:
    stop_requested = threading.Event()
    running: list[asyncio.Task] = []
    tasks = [
        asyncio.create_task(send_messages(socket)),
        asyncio.create_task(receive_messages(socket, stop_requested, running)),
    ]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        # A command still running when the page leaves is stopped in the instance, not left to its limit.
        stop_requested.set()
        for task in tasks:
            task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await close_if_open(socket.websocket, CLOSE_POLICY_VIOLATION, "The console closed; reload the page.")
    # The command's thread ends within a few seconds of the stop; its entry is still recorded for the next page.
    await asyncio.gather(*running, return_exceptions=True)


async def send_messages(socket: ConsoleSocket) -> None:
    """The only task that writes to the WebSocket: output, outcomes, heartbeats, and the close."""
    while True:
        try:
            message = await asyncio.wait_for(socket.outgoing.get(), timeout=HEARTBEAT_SECONDS)
        except TimeoutError:
            message = {"heartbeat": True}
        if isinstance(message, Closing):
            await socket.websocket.close(code=message.code, reason=message.reason)
            return
        await socket.websocket.send_json(message)


async def receive_messages(socket: ConsoleSocket, stop_requested: threading.Event, running: list) -> None:
    """Commands and stops from the page, until it leaves; a command sent while one runs is ignored (one at a time)."""
    while True:
        received = await socket.websocket.receive()
        if received["type"] == "websocket.disconnect":
            return
        message = parsed(received.get("text"))
        if message.get("stop"):
            stop_requested.set()
            continue
        is_running = any(not task.done() for task in running)
        if "command" not in message or is_running:
            continue
        if not has_session_change_token(socket.websocket, message.get("change_token")):
            socket.outgoing.put_nowait(Closing(CLOSE_POLICY_VIOLATION, PAGE_EXPIRED))
            continue
        stop_requested.clear()
        command = str(message["command"]).strip()
        running[:] = [asyncio.create_task(run_and_record(socket, command, stop_requested))]


def parsed(text: str | None) -> dict:
    try:
        message = json.loads(text or "")
    except json.JSONDecodeError:
        return {}
    return message if isinstance(message, dict) else {}


def has_session_change_token(websocket: WebSocket, change_token) -> bool:
    """The cookie comes with a socket opened by any page; the change token proves the console's own page sent the
    command, as for a posted one (design D5 of m2-manage-function-apps)."""
    session = session_of(websocket)
    return session is not None and session.user is not None and change_token == session.change_token


def session_of(websocket: WebSocket):
    return websocket.app.state.sessions.get(websocket.cookies.get(COOKIE_NAME))


async def run_and_record(socket: ConsoleSocket, command: str, stop_requested: threading.Event) -> None:
    """Runs the command in a worker thread (the Kubernetes client blocks), then records its entry in the user's console
    state like a posted one (D6), so that a reload shows it, and sends the outcome."""
    now = socket.websocket.app.state.clock()
    key = shell.console_key(socket.namespace, socket.name, socket.pod_name)
    console = shell.current_console(session_of(socket.websocket).consoles, key, now)
    if not command or console.was_closed_for_idleness:
        # The page reloads to show that the console was idle, as the post's redirect does.
        socket.outgoing.put_nowait({"reload": True})
        return
    where = (socket.namespace, socket.name, socket.pod_name)
    console_command = ConsoleCommand(*where, console.directory, command, limits=shell.STREAMED_COMMAND_LIMITS)
    on_output = output_sender(socket.outgoing, is_change_of_directory=shell.is_change_of_directory(command))
    try:
        run = await asyncio.to_thread(
            run_console_command, socket.websocket, console_command, on_output, stop_requested.is_set
        )
    except DebugRefused as error:
        socket.outgoing.put_nowait(closing_for(error))
        return
    except SignInError:
        socket.outgoing.put_nowait(Closing(CLOSE_POLICY_VIOLATION, SESSION_ENDED))
        return
    except Exception:
        # The task is kept until the page leaves, so an error here would otherwise never be seen: log it and end the
        # command on the page.
        logger.exception("Following a console command in %s/%s failed", socket.namespace, socket.pod_name)
        socket.outgoing.put_nowait({"outcome": COMMAND_FAILED, "directory": console.directory})
        return
    entry = shell.record_result(console, command, run, now)
    socket.outgoing.put_nowait({"outcome": entry.outcome, "directory": console.directory})


def output_sender(outgoing: asyncio.Queue, is_change_of_directory: bool):
    """Hands each chunk to the event loop as text; a character cut between two chunks is decoded when its rest
    comes. A `cd` prints where it went for the console, not for the page."""
    put = thread_safe_putter(outgoing)
    decoders = {name: codecs.getincrementaldecoder("utf-8")(errors="replace") for name in ("stdout", "stderr")}

    def send(stream_name: str, data: bytes) -> None:
        if is_change_of_directory and stream_name == "stdout":
            return
        text = decoders[stream_name].decode(data)
        if text:
            put({"output": text, "stream": stream_name})

    return send
