"""The command console of an instance (P003-C01; design D1-D3 of m3-debug-function-apps), Kudu CMD style: one command
at a time, each run as one exec in `sh -c`, from the working directory the console keeps for the user. A `cd` runs in
the instance too, and the directory it prints becomes the console's. A console unused for ten minutes starts over."""

import re
import shlex
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from console.instances import COMMAND_LIMITS, CommandResult

# Where a Function app's code lives in the Functions base images; Kudu's console starts in the site too.
STARTING_DIRECTORY = "/home/site/wwwroot"
IDLE_LIMIT = timedelta(minutes=10)
# The last commands shown on the page; older ones are dropped to keep the session small.
KEPT_ENTRIES = 20
CHANGE_DIRECTORY = re.compile(r"^\s*cd(\s.*)?$")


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


def command_argv(directory: str, command: str) -> list[str]:
    """The command as typed, from the console's directory; a `cd` also prints where it went."""
    script = f"cd {shlex.quote(directory)} && {command}"
    if is_change_of_directory(command):
        script += " && pwd"
    return ["/bin/sh", "-c", script]


def outcome_of(result: CommandResult) -> str:
    if result.is_timed_out:
        return f"Stopped after {COMMAND_LIMITS.timeout_seconds:g} seconds, the limit for a command."
    if result.is_truncated:
        return f"Stopped at {COMMAND_LIMITS.max_output_bytes // 1_000_000} MB of output, the limit for a command."
    return f"Exit code {result.exit_code}"


def record_result(console: ConsoleState, command: str, result: CommandResult, now: datetime) -> None:
    """Keeps the command's output on the console and, for a successful `cd`, its new directory."""
    directory_of_command = console.directory
    output = result.stdout_text()
    if is_change_of_directory(command) and result.is_success:
        console.directory = output.strip().splitlines()[-1] if output.strip() else console.directory
        output = ""
    entry = ConsoleEntry(directory_of_command, command, output, result.stderr_text(), outcome_of(result))
    console.entries = [*console.entries, entry][-KEPT_ENTRIES:]
    console.last_used = now
    console.was_closed_for_idleness = False
