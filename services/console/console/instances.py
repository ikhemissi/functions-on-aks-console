"""Commands in an instance of an app, run as the signed-in user (P003, ADR-0007; design D1, D3 of
m3-debug-function-apps): one Kubernetes exec per command in the app's first container, given as an argument list,
with a time limit and an output cap. The console, the file browser and the environment and process pages all use it.
A console command is followed (design D2-D4 of console-streamed-output): its output goes out as it comes, and a stop,
the time limit or the output cap stop its process group with execs of their own before the connection closes."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from kubernetes import client as kubernetes
from kubernetes.stream import stream

HTTP_FORBIDDEN = 403


@dataclass(frozen=True)
class ExecLimits:
    timeout_seconds: float
    max_output_bytes: int


# Owner's choices (D39): 30 s per command; 1 MB keeps the page usable. A streamed console command gets 5 minutes (D53).
COMMAND_LIMITS = ExecLimits(timeout_seconds=30, max_output_bytes=1_000_000)
# A 100 MB file is about 134 MB in base64; its transfer gets more time than a command.
DOWNLOAD_LIMITS = ExecLimits(timeout_seconds=300, max_output_bytes=140_000_000)
# A command gets 2 seconds to end after SIGINT, then SIGKILL; after 2 more the console closes the connection (D3).
STOP_GRACE_SECONDS = 2.0
# A silent exec connection gets a WebSocket ping this often: an idle connection to the API server was dropped after
# about 4 minutes on the cluster (V36), which left a 5-minute command unanswered [Inference: an idle timeout on the path].
KEEPALIVE_SECONDS = 30.0
STOPPED_ON_REQUEST = "request"
STOPPED_AT_TIME_LIMIT = "time limit"
STOPPED_AT_OUTPUT_LIMIT = "output limit"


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
    is_stopped: bool = False
    # The exec's connection broke before the command's end was read.
    is_connection_lost: bool = False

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
    connection = open_exec(api_client, instance, argv)
    try:
        return collect_output(connection, limits)
    finally:
        connection.close()


def open_exec(api_client, instance: Instance, argv: list[str]):
    """The exec's connection, open: the caller reads it and closes it."""
    core_api = kubernetes.CoreV1Api(api_client)
    try:
        return stream(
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


@dataclass
class CommandFollower:
    """The caller's side of a followed command: where its output goes as it comes (`on_output(stream, data)` with
    "stdout" or "stderr"), whether the user asked to stop it, and how to signal its process group ("INT", "KILL") with
    an exec of its own."""

    on_output: Callable[[str, bytes], None]
    is_stop_requested: Callable[[], bool]
    send_signal: Callable[[str], None]


@dataclass
class KeptOutput:
    """The output kept up to the cap; what fits is passed on as it comes."""

    max_bytes: int
    on_output: Callable[[str, bytes], None]
    stdout: bytearray = field(default_factory=bytearray)
    stderr: bytearray = field(default_factory=bytearray)
    is_full: bool = False

    def add(self, stream_name: str, data: bytes) -> None:
        if not data:
            return
        room = max(0, self.max_bytes - len(self.stdout) - len(self.stderr))
        if len(data) > room:
            self.is_full = True
        kept = data[:room]
        if not kept:
            return
        (self.stdout if stream_name == "stdout" else self.stderr).extend(kept)
        self.on_output(stream_name, kept)


@dataclass
class CommandStop:
    """The stop of a followed command (D3): SIGINT once, SIGKILL if it has not ended 2 seconds later, and giving up on
    the connection 2 seconds after that."""

    send_signal: Callable[[str], None]
    reason: str = ""
    interrupted_at: float | None = None
    killed_at: float | None = None

    def begin(self, reason: str, now: float) -> None:
        if self.reason:
            return
        self.reason = reason
        self.interrupted_at = now
        self.send_signal("INT")

    def finish_without_connection(self) -> None:
        """The connection broke during a stop: the SIGKILL still goes out after the grace period, so that the command
        ends in the instance."""
        if self.interrupted_at is None or self.killed_at is not None:
            return
        time.sleep(STOP_GRACE_SECONDS)
        self.killed_at = time.monotonic()
        self.send_signal("KILL")

    def has_given_up(self, now: float) -> bool:
        if self.interrupted_at is None:
            return False
        if self.killed_at is None:
            if now - self.interrupted_at >= STOP_GRACE_SECONDS:
                self.killed_at = now
                self.send_signal("KILL")
            return False
        return now - self.killed_at >= STOP_GRACE_SECONDS


def follow_command(connection, limits: ExecLimits, follower: CommandFollower) -> CommandResult:
    """Reads the command's output until it ends; a stop request, the time limit or the cap stop it in the instance.
    The read waits at most a second, so that a stop and the limit are noticed promptly."""
    deadline = time.monotonic() + limits.timeout_seconds
    output = KeptOutput(limits.max_output_bytes, follower.on_output)
    stop = CommandStop(follower.send_signal)
    keepalive = Keepalive(connection, time.monotonic())
    is_connection_lost = False
    while connection.is_open():
        now = time.monotonic()
        if follower.is_stop_requested():
            stop.begin(STOPPED_ON_REQUEST, now)
        if now >= deadline:
            stop.begin(STOPPED_AT_TIME_LIMIT, now)
        if output.is_full:
            stop.begin(STOPPED_AT_OUTPUT_LIMIT, now)
        if stop.has_given_up(now):
            break
        try:
            keepalive.ping_if_silent(now)
            read_available(connection, output, keepalive)
        except Exception:  # noqa: BLE001 - any failure of the exec's socket ends the command the same way
            is_connection_lost = True
            stop.finish_without_connection()
            break
    if not is_connection_lost:
        read_available(connection, output, keepalive, timeout=0)
    return CommandResult(
        bytes(output.stdout),
        bytes(output.stderr),
        exit_code=None if stop.reason or is_connection_lost or connection.is_open() else connection.returncode,
        is_timed_out=stop.reason == STOPPED_AT_TIME_LIMIT,
        is_truncated=stop.reason == STOPPED_AT_OUTPUT_LIMIT,
        is_stopped=stop.reason == STOPPED_ON_REQUEST,
        is_connection_lost=is_connection_lost and not stop.reason,
    )


@dataclass
class Keepalive:
    """Pings the exec's WebSocket when it has been silent for KEEPALIVE_SECONDS, so that the path keeps it open."""

    connection: object
    heard_at: float

    def ping_if_silent(self, now: float) -> None:
        socket = getattr(self.connection, "sock", None)
        if socket is None or now - self.heard_at < KEEPALIVE_SECONDS:
            return
        socket.ping()
        self.heard_at = now


def read_available(connection, output: KeptOutput, keepalive: Keepalive, timeout: float = 1) -> None:
    if timeout:
        connection.update(timeout=timeout)
    stdout = connection.read_stdout(timeout=0)
    stderr = connection.read_stderr(timeout=0)
    if stdout or stderr:
        keepalive.heard_at = time.monotonic()
    output.add("stdout", stdout)
    output.add("stderr", stderr)
