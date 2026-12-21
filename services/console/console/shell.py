"""The command console of an instance (P003-C01; design D1-D3 of m3-debug-function-apps), Kudu CMD style: one command
at a time, each run as one exec in `sh -c`, from the working directory the console keeps for the user. A `cd` runs in
the instance too, and the directory it prints becomes the console's. A console unused for ten minutes starts over.
Each command runs in its own process group, whose id it writes first on stderr, so that a stop reaches the command and
its children (design D2, D3 of console-streamed-output)."""

import re
import shlex
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from console.instances import COMMAND_LIMITS, CommandResult, ExecLimits

# Where a Function app's code lives in the Functions base images; Kudu's console starts in the site too.
STARTING_DIRECTORY = "/home/site/wwwroot"
IDLE_LIMIT = timedelta(minutes=10)
# The last commands shown on the page; older ones are dropped to keep the session small.
KEPT_ENTRIES = 20
CHANGE_DIRECTORY = re.compile(r"^\s*cd(\s.*)?$")
# Owner's choice (D53): 5 minutes for a command streamed to the page; a post waits for the whole command behind the
# ingress, so it keeps 30 seconds.
STREAMED_COMMAND_LIMITS = ExecLimits(timeout_seconds=300, max_output_bytes=COMMAND_LIMITS.max_output_bytes)
POSTED_COMMAND_LIMITS = COMMAND_LIMITS
# The record separator around the process id. The script writes it as the escape `\036` for printf: an exec argument
# with a raw control character can fail in the instance.
PROCESS_MARKER = b"\x1e"
# What `setsid -w` writes when the console's stop killed its child; noise after a stop, so it is not shown.
SETSID_CHILD_KILLED = re.compile(rb"setsid: child \d+ did not exit normally[^\n]*\n?")
WRITE_PROCESS_ID = "printf '\\036%s\\036' \"$$\" >&2"
# `setsid` puts the script in a session and process group of its own; a shell that cannot find it exits with 127.
IN_OWN_PROCESS_GROUP = 'exec setsid -w /bin/sh -c "$1"'
SETSID_MISSING_EXIT_CODE = 127
NO_PROCESS_GROUP_NOTE = "This image has no setsid: Stop reaches the command's shell only, not its children."


@dataclass(frozen=True)
class ConsoleEntry:
    directory: str
    command: str
    output: str
    errors: str
    outcome: str


@dataclass
class ConsoleState:
    last_used: datetime
    directory: str = STARTING_DIRECTORY
    entries: list[ConsoleEntry] = field(default_factory=list)
    was_closed_for_idleness: bool = False


def console_key(namespace: str, app_name: str, pod_name: str) -> str:
    return f"{namespace}/{app_name}/{pod_name}"


def current_console(consoles: dict, key: str, now: datetime) -> ConsoleState:
    """The user's console for this instance; a new one when there was none or it was idle too long (P003-C01-AC3)."""
    console = consoles.get(key)
    if console is None:
        console = ConsoleState(last_used=now)
        consoles[key] = console
        return console
    if now - console.last_used >= IDLE_LIMIT:
        console = ConsoleState(last_used=now, was_closed_for_idleness=True)
        consoles[key] = console
    return console


def is_change_of_directory(command: str) -> bool:
    return CHANGE_DIRECTORY.match(command) is not None


def command_script(directory: str, command: str) -> str:
    """The command as typed, from the console's directory, after writing its process id; a `cd` also prints where it
    went."""
    script = f"{WRITE_PROCESS_ID}; cd {shlex.quote(directory)} && {command}"
    if is_change_of_directory(command):
        script += " && pwd"
    return script


def grouped_command_argv(directory: str, command: str) -> list[str]:
    """The script, given as an argument, in a process group of its own."""
    return ["/bin/sh", "-c", IN_OWN_PROCESS_GROUP, "sh", command_script(directory, command)]


def ungrouped_command_argv(directory: str, command: str) -> list[str]:
    """The script alone, for an image without `setsid`."""
    return ["/bin/sh", "-c", command_script(directory, command)]


def stop_argv(process_target: str, signal_name: str) -> list[str]:
    """`kill` of the shell (a builtin, unlike /bin/kill, present in every image); a negative target is a group."""
    return ["/bin/sh", "-c", f"kill -{signal_name} {process_target}"]


class MarkedOutput:
    """The output of a console script: takes the process id out of the start of stderr, then passes the output on.
    Until the id has come, the output is held, so that the try in an image without `setsid` shows nothing."""

    def __init__(self, forward: Callable[[str, bytes], None], is_process_group: bool) -> None:
        self.forward = forward
        self.is_process_group = is_process_group
        self.process_target: str | None = None
        self.held: list[tuple[str, bytes]] = []
        self.unread_stderr = b""
        self.stdout = bytearray()
        self.stderr = bytearray()

    def add(self, stream_name: str, data: bytes) -> None:
        if self.process_target is not None:
            self.pass_on(stream_name, data)
            return
        if stream_name == "stderr":
            self.unread_stderr += data
            self.read_process_id()
            return
        self.held.append((stream_name, data))

    def read_process_id(self) -> None:
        end = self.unread_stderr.find(PROCESS_MARKER, 1)
        if not self.unread_stderr.startswith(PROCESS_MARKER) or end == -1:
            return
        process_id = self.unread_stderr[1:end].decode("ascii", errors="replace")
        if not process_id.isdigit():
            # Only digits ever reach the stop command's shell.
            return
        self.process_target = f"-{process_id}" if self.is_process_group else process_id
        rest = self.unread_stderr[end + 1 :]
        self.unread_stderr = b""
        self.pass_held_on()
        self.pass_on("stderr", rest)

    def pass_held_on(self) -> None:
        for stream_name, data in self.held:
            self.pass_on(stream_name, data)
        self.held = []

    def pass_on(self, stream_name: str, data: bytes) -> None:
        if stream_name == "stderr" and self.is_process_group:
            data = SETSID_CHILD_KILLED.sub(b"", data)
        if not data:
            return
        (self.stdout if stream_name == "stdout" else self.stderr).extend(data)
        self.forward(stream_name, data)

    def is_setsid_missing(self, result: CommandResult) -> bool:
        """The shell exited with 127 before the script started: `setsid` is not in the image."""
        return self.is_process_group and self.process_target is None and result.exit_code == SETSID_MISSING_EXIT_CODE

    def finish(self, result: CommandResult) -> CommandResult:
        """The result with the output as passed on: without the process id, and with anything still held."""
        if self.process_target is None:
            self.pass_held_on()
            self.pass_on("stderr", self.unread_stderr)
            self.unread_stderr = b""
        return replace(result, stdout=bytes(self.stdout), stderr=bytes(self.stderr))


@dataclass(frozen=True)
class CommandRun:
    """A console command's result, the limits it ran with, and whether Stop could reach its children."""

    result: CommandResult
    limits: ExecLimits
    has_process_group: bool = True


def duration_of(seconds: float) -> str:
    if seconds >= 60 and seconds % 60 == 0:
        minutes = int(seconds // 60)
        return f"{minutes} minute{'s' if minutes > 1 else ''}"
    return f"{seconds:g} seconds"


def outcome_of(result: CommandResult, limits: ExecLimits = COMMAND_LIMITS) -> str:
    if result.is_stopped:
        return "Stopped."
    if result.is_timed_out:
        return f"Stopped after {duration_of(limits.timeout_seconds)}, the limit for a command."
    if result.is_truncated:
        return f"Stopped at {limits.max_output_bytes // 1_000_000} MB of output, the limit for a command."
    if result.is_connection_lost:
        return "The connection to the instance ended before the command did; it may still run (see Processes)."
    return f"Exit code {result.exit_code}"


def outcome_of_run(run: CommandRun) -> str:
    outcome = outcome_of(run.result, run.limits)
    if run.has_process_group:
        return outcome
    return f"{outcome} {NO_PROCESS_GROUP_NOTE}"


def record_result(console: ConsoleState, command: str, run: CommandRun, now: datetime) -> ConsoleEntry:
    """Keeps the command's output on the console and, for a successful `cd`, its new directory."""
    result = run.result
    directory_of_command = console.directory
    output = result.stdout_text()
    if is_change_of_directory(command) and result.is_success:
        console.directory = output.strip().splitlines()[-1] if output.strip() else console.directory
        output = ""
    entry = ConsoleEntry(directory_of_command, command, output, result.stderr_text(), outcome_of_run(run))
    console.entries = [*console.entries, entry][-KEPT_ENTRIES:]
    console.last_used = now
    console.was_closed_for_idleness = False
    return entry
