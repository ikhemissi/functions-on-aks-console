"""A fake of running commands in instances (console.instances.run_in_instance): answers each argument list with a
configured result, records each call with the token it was made with, and can refuse every exec as the API server
does for a user without the debugger role."""

from dataclasses import dataclass

from console.instances import CommandResult, ExecLimits, ExecRefusedError, Instance

COMMAND_NOT_FOUND = CommandResult(stdout=b"", stderr=b"sh: command not found\n", exit_code=127)


@dataclass(frozen=True)
class ExecCall:
    instance: Instance
    argv: list[str]
    authorization: str
    limits: ExecLimits


class FakeInstances:
    def __init__(self) -> None:
        self.results: dict[tuple[str, ...], CommandResult] = {}
        self.calls: list[ExecCall] = []
        self.is_exec_refused = False

    def answer(self, argv: list[str], stdout: bytes = b"", stderr: bytes = b"", exit_code: int = 0) -> None:
        self.results[tuple(argv)] = CommandResult(stdout=stdout, stderr=stderr, exit_code=exit_code)

    def answer_with(self, argv: list[str], result: CommandResult) -> None:
        self.results[tuple(argv)] = result

    def run(self, api_client, instance: Instance, argv: list[str], limits: ExecLimits) -> CommandResult:
        authorization = api_client.configuration.api_key["authorization"]
        self.calls.append(ExecCall(instance, list(argv), authorization, limits))
        if self.is_exec_refused:
            raise ExecRefusedError("pods/exec is forbidden")
        return self.results.get(tuple(argv), COMMAND_NOT_FOUND)
