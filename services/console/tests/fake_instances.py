"""A fake of running commands in instances (console.instances.run_in_instance): answers each argument list with a
configured result, records each call with the token it was made with, and can refuse every exec as the API server
does for a user without the debugger role."""

import time
from dataclasses import dataclass

from console import shell
from console.instances import CommandResult, ExecLimits, ExecRefusedError, Instance

COMMAND_NOT_FOUND = CommandResult(stdout=b"", stderr=b"sh: command not found\n", exit_code=127)
FAKE_PROCESS_ID = 4242
SIGINT_EXIT_CODE = 130
SIGKILL_EXIT_CODE = 137


class FakeCommandConnection:
    """Stands for the Kubernetes exec stream (the client's WSClient, as `console.instances.open_exec` returns it), with
    its interface: one chunk of each stream per update, then the exit code; a command that keeps running ends only when
    a stop exec signals it."""

    def __init__(self, stdout_chunks, stderr_chunks, exit_code, keeps_running=False, ignores_interrupt=False):
        self.stdout_chunks = list(stdout_chunks)
        self.stderr_chunks = list(stderr_chunks)
        self.returncode = exit_code
        self.keeps_running = keeps_running
        self.ignores_interrupt = ignores_interrupt
        self._pending = {"stdout": b"", "stderr": b""}

    def is_open(self) -> bool:
        return self.keeps_running or bool(self.stdout_chunks or self.stderr_chunks)

    def update(self, timeout: float) -> None:
        if not (self.stdout_chunks or self.stderr_chunks):
            time.sleep(min(timeout, 0.01))
        if self.stdout_chunks:
            self._pending["stdout"] += self.stdout_chunks.pop(0)
        if self.stderr_chunks:
            self._pending["stderr"] += self.stderr_chunks.pop(0)

    def read_stdout(self, timeout: float) -> bytes:
        data, self._pending["stdout"] = self._pending["stdout"], b""
        return data

    def read_stderr(self, timeout: float) -> bytes:
        data, self._pending["stderr"] = self._pending["stderr"], b""
        return data

    def signal(self, signal_name: str) -> None:
        if signal_name == "INT" and self.ignores_interrupt:
            return
        self.keeps_running = False
        self.returncode = SIGINT_EXIT_CODE if signal_name == "INT" else SIGKILL_EXIT_CODE

    def close(self) -> None:
        self.keeps_running = False


@dataclass(frozen=True)
class ExecCall:
    instance: Instance
    argv: list[str]
    authorization: str
    limits: ExecLimits | None


class FakeInstances:
    def __init__(self) -> None:
        self.results: dict[tuple[str, ...], CommandResult] = {}
        self.calls: list[ExecCall] = []
        self.is_exec_refused = False
        self.is_setsid_missing = False
        self.is_interrupt_ignored = False
        self.running: list[FakeCommandConnection] = []

    def answer(self, argv: list[str], stdout: bytes = b"", stderr: bytes = b"", exit_code: int = 0) -> None:
        self.results[tuple(argv)] = CommandResult(stdout=stdout, stderr=stderr, exit_code=exit_code)

    def answer_with(self, argv: list[str], result: CommandResult) -> None:
        self.results[tuple(argv)] = result

    def run(self, api_client, instance: Instance, argv: list[str], limits: ExecLimits) -> CommandResult:
        authorization = api_client.configuration.api_key["authorization"]
        self.calls.append(ExecCall(instance, list(argv), authorization, limits))
        if self.is_exec_refused:
            raise ExecRefusedError("pods/exec is forbidden")
        if argv[:2] == ["/bin/sh", "-c"] and argv[2].startswith("kill -"):
            signal_name = argv[2].split()[1].removeprefix("-")
            for connection in self.running:
                connection.signal(signal_name)
            return CommandResult(stdout=b"", stderr=b"", exit_code=0)
        return self.results.get(tuple(argv), COMMAND_NOT_FOUND)

    def open_exec(self, api_client, instance: Instance, argv: list[str]) -> FakeCommandConnection:
        """A console script: writes its process id first on stderr, as the real script does, unless setsid is missing."""
        authorization = api_client.configuration.api_key["authorization"]
        self.calls.append(ExecCall(instance, list(argv), authorization, None))
        if self.is_exec_refused:
            raise ExecRefusedError("pods/exec is forbidden")
        is_grouped = argv[2] == shell.IN_OWN_PROCESS_GROUP
        if is_grouped and self.is_setsid_missing:
            return FakeCommandConnection([], [b"sh: 1: exec: setsid: not found\n"], 127)
        result = self.results.get(tuple(argv), COMMAND_NOT_FOUND)
        marker = shell.PROCESS_MARKER + str(FAKE_PROCESS_ID).encode() + shell.PROCESS_MARKER
        stdout_chunks = [chunk for chunk in result.stdout.split(b"\n") if chunk]
        stdout_chunks = [chunk + b"\n" for chunk in stdout_chunks]
        connection = FakeCommandConnection(
            stdout_chunks,
            [marker, result.stderr],
            result.exit_code,
            keeps_running=result.is_timed_out,
            ignores_interrupt=self.is_interrupt_ignored,
        )
        self.running.append(connection)
        return connection
