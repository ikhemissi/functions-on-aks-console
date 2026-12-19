"""The pages that look inside an instance (P003): the command console, the file browser, and the environment and
process pages. Each one checks the debugger role (console.debugging), finds the instance among the app's own, and runs
its commands as the signed-in user (console.instances); a command typed in the console is a guarded post, or a message
on the console's WebSocket (console.console_socket), both run by `run_console_command`."""

import html
import posixpath
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from kubernetes import client as kubernetes
from starlette.concurrency import run_in_threadpool
from starlette.requests import HTTPConnection

from console import auth, cluster, files, runtime, shell
from console.change_requests import ChangeRefusedError, change_token_of, read_change_form
from console.debugging import DEBUGGER_ROLE_NEEDED, can_debug, find_instance
from console.instances import (
    COMMAND_LIMITS,
    DOWNLOAD_LIMITS,
    CommandFollower,
    CommandResult,
    ExecLimits,
    ExecRefusedError,
    Instance,
    follow_command,
)
from console.logs import InstanceNotFoundError
from console.sessions import COOKIE_NAME

router = APIRouter()
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
INSTANCE_PATH = "/apps/{namespace}/{name}/instances/{instance}"


class DebugRefused(Exception):
    def __init__(self, reason: str, status_code: int) -> None:
        super().__init__(reason)
        self.status_code = status_code


def instance_url(namespace: str, name: str, instance: str) -> str:
    return f"/apps/{namespace}/{name}/instances/{instance}"


def refused_page(request: Request, error: DebugRefused, namespace: str, name: str) -> HTMLResponse:
    context = {"user": auth.signed_in_user(request), "reason": str(error), "namespace": namespace, "name": name}
    return request.app.state.templates.TemplateResponse(
        request, "debug_refused.html", context, status_code=error.status_code
    )


@contextmanager
def debuggable_instance(connection: HTTPConnection, namespace: str, name: str, pod_name: str):
    """The user's API client, the app's Deployment and the instance, for an instance the user may debug; the cluster's
    refusals, in the checks or in the body, become a DebugRefused that says why."""
    user = auth.signed_in_user(connection)
    aks_token = connection.app.state.identity.aks_token(user.account_id)
    try:
        with cluster.api_client_for(connection.app.state.settings, aks_token) as api_client:
            if not can_debug(api_client, namespace):
                raise DebugRefused(DEBUGGER_ROLE_NEEDED, HTTP_FORBIDDEN)
            deployment, instance = find_instance(api_client, namespace, name, pod_name)
            yield api_client, deployment, instance
    except ExecRefusedError as error:
        raise DebugRefused(DEBUGGER_ROLE_NEEDED, HTTP_FORBIDDEN) from error
    except cluster.NoAccessError as error:
        raise DebugRefused("Your role on this namespace does not allow this.", HTTP_FORBIDDEN) from error
    except (cluster.AppNotFoundError, InstanceNotFoundError) as error:
        raise DebugRefused("This instance is no longer running; open the app page again.", HTTP_NOT_FOUND) from error
    except kubernetes.ApiException as error:
        if error.status != HTTP_FORBIDDEN:
            raise
        raise DebugRefused(DEBUGGER_ROLE_NEEDED, HTTP_FORBIDDEN) from error


def inside_instance(request: Request, namespace: str, name: str, pod_name: str, look):
    """Runs `look(run, deployment, read_config_map)` for an instance the user may debug, where `run(argv, limits)`
    runs a command in it as the user; the cluster's refusals become a page that says why."""
    with debuggable_instance(request, namespace, name, pod_name) as (api_client, deployment, instance):

        def run(argv: list[str], limits=COMMAND_LIMITS):
            return request.app.state.run_in_instance(api_client, instance, argv, limits)

        def read_config_map(config_map_name: str):
            return cluster.read_config_map_data(api_client, namespace, config_map_name)

        return look(run, deployment, read_config_map)


@dataclass(frozen=True)
class ConsoleCommand:
    """A command typed in an instance's console, where it runs and with which limits."""

    namespace: str
    name: str
    pod_name: str
    directory: str
    command: str
    limits: ExecLimits


def run_console_command(
    connection: HTTPConnection,
    console_command: ConsoleCommand,
    on_output: Callable[[str, bytes], None],
    is_stop_requested: Callable[[], bool],
) -> shell.CommandRun:
    """Runs the command in its own process group, or, in an image without `setsid`, alone (design D2 of
    console-streamed-output). Blocking: callers run it in a worker thread."""
    where = (console_command.namespace, console_command.name, console_command.pod_name)
    limits = console_command.limits
    with debuggable_instance(connection, *where) as (api_client, _deployment, instance):

        def run_script(is_process_group: bool) -> tuple[CommandResult, shell.MarkedOutput]:
            argv_of = shell.grouped_command_argv if is_process_group else shell.ungrouped_command_argv
            argv = argv_of(console_command.directory, console_command.command)
            output = shell.MarkedOutput(on_output, is_process_group)
            follower = CommandFollower(output.add, is_stop_requested, signal_sender(connection, instance, output))
            exec_connection = connection.app.state.open_exec(api_client, instance, argv)
            try:
                return follow_command(exec_connection, limits, follower), output
            finally:
                exec_connection.close()

        result, output = run_script(is_process_group=True)
        if not output.is_setsid_missing(result):
            return shell.CommandRun(output.finish(result), limits)
        result, output = run_script(is_process_group=False)
        return shell.CommandRun(output.finish(result), limits, has_process_group=False)


def signal_sender(connection: HTTPConnection, instance: Instance, output: shell.MarkedOutput):
    def send_signal(signal_name: str) -> None:
        if output.process_target is None:
            # The script has not said where it runs yet: nothing to signal; the console closes the connection.
            return
        stop_as_user(connection, instance, shell.stop_argv(output.process_target, signal_name))

    return send_signal


def stop_as_user(connection: HTTPConnection, instance: Instance, argv: list[str]) -> None:
    """A stop is an exec of its own, with the user's current token, so that the audit log shows who stopped what
    (ADR-0002): a command can outlive one token."""
    user = auth.signed_in_user(connection)
    if user is None:
        return
    aks_token = connection.app.state.identity.aks_token(user.account_id)
    with cluster.api_client_for(connection.app.state.settings, aks_token) as api_client:
        connection.app.state.run_in_instance(api_client, instance, argv, COMMAND_LIMITS)


def page(request: Request, template: str, namespace: str, name: str, instance: str, **context) -> HTMLResponse:
    base = {
        "user": auth.signed_in_user(request),
        "namespace": namespace,
        "name": name,
        "instance": instance,
        "url": instance_url(namespace, name, instance),
    }
    return request.app.state.templates.TemplateResponse(request, template, {**base, **context})


def session_of(request: Request):
    return request.app.state.sessions.get(request.cookies.get(COOKIE_NAME))


# Command console (P003-C01)


@router.get(INSTANCE_PATH + "/console", response_class=HTMLResponse)
def console_page(request: Request, user: auth.CurrentUser, namespace: str, name: str, instance: str):
    try:
        inside_instance(request, namespace, name, instance, lambda run, deployment, read: None)
    except DebugRefused as error:
        return refused_page(request, error, namespace, name)
    session = session_of(request)
    now = request.app.state.clock()
    console = shell.current_console(session.consoles, shell.console_key(namespace, name, instance), now)
    # The notice is shown once; the next command then runs in the new console.
    was_closed_for_idleness, console.was_closed_for_idleness = console.was_closed_for_idleness, False
    context = {"console": console, "was_closed": was_closed_for_idleness, "change_token": change_token_of(session)}
    return page(request, "console.html", namespace, name, instance, **context)


@router.post(INSTANCE_PATH + "/console", response_model=None)
async def run_command(request: Request, user: auth.CurrentUser, namespace: str, name: str, instance: str):
    url = instance_url(namespace, name, instance)
    try:
        form = await read_change_form(request)
    except ChangeRefusedError as error:
        return refused_page(request, DebugRefused(str(error), HTTP_FORBIDDEN), namespace, name)
    command = form.get("command", "").strip()
    session = session_of(request)
    now = request.app.state.clock()
    console = shell.current_console(session.consoles, shell.console_key(namespace, name, instance), now)
    if not command or console.was_closed_for_idleness:
        # A command typed into a console that closed meanwhile is not run: the user sees the new console first.
        return RedirectResponse(f"{url}/console", status_code=303)
    console_command = ConsoleCommand(
        namespace, name, instance, console.directory, command, limits=shell.POSTED_COMMAND_LIMITS
    )
    try:
        # A command can run 30 seconds: off the event loop, so that other pages and the health probe keep answering.
        run = await run_in_threadpool(run_console_command, request, console_command, ignore_output, never_stop)
    except DebugRefused as error:
        return refused_page(request, error, namespace, name)
    shell.record_result(console, command, run, now)
    return RedirectResponse(f"{url}/console", status_code=303)


def ignore_output(stream_name: str, data: bytes) -> None:
    """A posted command's output is shown when it ends."""


def never_stop() -> bool:
    return False


# Files (P003-C02)


@router.get(INSTANCE_PATH + "/files", response_class=HTMLResponse)
def files_page(request: Request, user: auth.CurrentUser, namespace: str, name: str, instance: str, path: str = ""):
    try:
        directory = files.normalised_path(path or shell.STARTING_DIRECTORY)
    except files.FileRefusedError as error:
        return refused_page(request, DebugRefused(str(error), 400), namespace, name)
    try:
        result = inside_instance(
            request, namespace, name, instance, lambda run, deployment, read: run(files.listing_argv(directory))
        )
    except DebugRefused as error:
        return refused_page(request, error, namespace, name)
    context = {
        "directory": directory,
        "parent": files.parent_of(directory),
        "entries": files.parse_listing(result.stdout) if result.is_success else [],
        "error": "" if result.is_success else (result.stderr_text().strip() or shell.outcome_of(result)),
        "join": posixpath.join,
    }
    return page(request, "files.html", namespace, name, instance, **context)


@router.get(INSTANCE_PATH + "/files/download", response_model=None)
def download_file(request: Request, user: auth.CurrentUser, namespace: str, name: str, instance: str, path: str):
    def read_file(run, deployment, read_config_map) -> bytes:
        file_path = files.normalised_path(path)
        files.check_downloadable(run(files.stat_argv(file_path)))
        return files.decode_content(run(files.content_argv(file_path), DOWNLOAD_LIMITS))

    try:
        content = inside_instance(request, namespace, name, instance, read_file)
    except DebugRefused as error:
        return refused_page(request, error, namespace, name)
    except files.FileRefusedError as error:
        return refused_page(request, DebugRefused(str(error), 400), namespace, name)
    file_name = posixpath.basename(path).replace('"', "") or "file"
    headers = {"Content-Disposition": f'attachment; filename="{file_name}"'}
    return Response(content, media_type="application/octet-stream", headers=headers)


# Environment and processes (P003-C03)


@router.get(INSTANCE_PATH + "/environment", response_class=HTMLResponse)
def environment_page(request: Request, user: auth.CurrentUser, namespace: str, name: str, instance: str):
    def read_environment(run, deployment, read_config_map):
        result = run(runtime.ENVIRONMENT_ARGV)
        container = deployment.spec.template.spec.containers[0]
        return runtime.attribute_environment(runtime.parse_environ(result.stdout), container, read_config_map)

    try:
        variables = inside_instance(request, namespace, name, instance, read_environment)
    except DebugRefused as error:
        return refused_page(request, error, namespace, name)
    return page(request, "environment.html", namespace, name, instance, variables=variables)


@router.get(INSTANCE_PATH + "/processes", response_class=HTMLResponse)
def processes_page(request: Request, user: auth.CurrentUser, namespace: str, name: str, instance: str):
    try:
        processes = read_processes(request, namespace, name, instance)
    except DebugRefused as error:
        return refused_page(request, error, namespace, name)
    return page(request, "processes.html", namespace, name, instance, processes=processes)


@router.get(INSTANCE_PATH + "/processes/table", response_class=HTMLResponse)
def processes_table(request: Request, user: auth.CurrentUser, namespace: str, name: str, instance: str):
    """The table alone, which the processes page fetches again every 5 seconds (P003-C03-AC1)."""
    try:
        processes = read_processes(request, namespace, name, instance)
    except DebugRefused as error:
        return HTMLResponse(f"<p>{html.escape(str(error))}</p>", status_code=error.status_code)
    return page(request, "processes_table.html", namespace, name, instance, processes=processes)


def read_processes(request: Request, namespace: str, name: str, instance: str) -> list[runtime.Process]:
    result = inside_instance(
        request, namespace, name, instance, lambda run, deployment, read: run(runtime.PROCESSES_ARGV)
    )
    return runtime.parse_processes(result.stdout)
