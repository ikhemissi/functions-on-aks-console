"""Commands in an instance of an app, run as the signed-in user (P003, ADR-0007; design D1, D3 of
m3-debug-function-apps): one Kubernetes exec per command in the app's first container, given as an argument list,
with a time limit and an output cap. The console, the file browser and the environment and process pages all use it."""

import time
from dataclasses import dataclass

from kubernetes import client as kubernetes
from kubernetes.stream import stream

HTTP_FORBIDDEN = 403


@dataclass(frozen=True)
class ExecLimits:
    timeout_seconds: float
    max_output_bytes: int


# Owner's choices (D39): 30 s per command; 1 MB keeps the page usable.
COMMAND_LIMITS = ExecLimits(timeout_seconds=30, max_output_bytes=1_000_000)
# A 100 MB file is about 134 MB in base64; its transfer gets more time than a command.
DOWNLOAD_LIMITS = ExecLimits(timeout_seconds=300, max_output_bytes=140_000_000)


@dataclass(frozen=True)
class Instance:
    namespace: str
    pod: str
    container: str


@dataclass(frozen=True)
class CommandResult:
    stdout: bytes
    stderr: bytes
    exit_code: int | None
    is_timed_out: bool = False
    is_truncated: bool = False

    @property
    def is_success(self) -> bool:
        return self.exit_code == 0

    def stdout_text(self) -> str:
        return self.stdout.decode("utf-8", errors="replace")

    def stderr_text(self) -> str:
        return self.stderr.decode("utf-8", errors="replace")


class ExecRefusedError(Exception):
    """The API server refused the exec: the user's roles do not allow `pods/exec` here."""


def run_in_instance(api_client, instance: Instance, argv: list[str], limits: ExecLimits) -> CommandResult:
    core_api = kubernetes.CoreV1Api(api_client)
    try:
        connection = stream(
            core_api.connect_get_namespaced_pod_exec,
            instance.pod,
            instance.namespace,
            command=argv,
            container=instance.container,
            stdin=False,
            stdout=True,
            stderr=True,
            tty=False,
            binary=True,
            _preload_content=False,
        )
    except kubernetes.ApiException as error:
        if is_forbidden(error):
            raise ExecRefusedError(str(error)) from error
        raise
    try:
        return collect_output(connection, limits)
    finally:
        connection.close()


def is_forbidden(error: kubernetes.ApiException) -> bool:
    # A refused WebSocket handshake comes back as status 0 with the HTTP status in the reason.
    return error.status == HTTP_FORBIDDEN or "403" in str(error.reason or "")


def collect_output(connection, limits: ExecLimits) -> CommandResult:
    """Reads stdout and stderr until the command ends, the time limit passes or the output reaches the cap."""
    deadline = time.monotonic() + limits.timeout_seconds
    stdout, stderr = bytearray(), bytearray()
    while connection.is_open():
        if time.monotonic() >= deadline:
            return CommandResult(bytes(stdout), bytes(stderr), exit_code=None, is_timed_out=True)
        connection.update(timeout=1)
        stdout += connection.read_stdout(timeout=0)
        stderr += connection.read_stderr(timeout=0)
        if len(stdout) + len(stderr) > limits.max_output_bytes:
            kept_stdout = bytes(stdout[: limits.max_output_bytes])
            kept_stderr = bytes(stderr[: max(0, limits.max_output_bytes - len(kept_stdout))])
            return CommandResult(kept_stdout, kept_stderr, exit_code=None, is_truncated=True)
    stdout += connection.read_stdout(timeout=0)
    stderr += connection.read_stderr(timeout=0)
    return CommandResult(bytes(stdout), bytes(stderr), exit_code=connection.returncode)
