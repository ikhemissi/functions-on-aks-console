"""Running a command in an instance (P003-C01-AC3, design D1 and D3 of m3-debug-function-apps): output, exit code, the
time limit and the output cap, against a fake exec connection with the Kubernetes client's interface."""

from console.instances import ExecLimits, collect_output


class FakeExecConnection:
    """Gives out one chunk of stdout and stderr per update, then closes with the exit code, like the client's WSClient."""

    def __init__(self, stdout_chunks: list[bytes], stderr_chunks: list[bytes] | None = None, exit_code: int = 0):
        self.stdout_chunks = list(stdout_chunks)
        self.stderr_chunks = list(stderr_chunks or [])
        self.returncode = exit_code
        self.never_ends = False
        self._pending_stdout = b""
        self._pending_stderr = b""

    def is_open(self) -> bool:
        return self.never_ends or bool(self.stdout_chunks or self.stderr_chunks)

    def update(self, timeout: float) -> None:
        if self.stdout_chunks:
            self._pending_stdout += self.stdout_chunks.pop(0)
        if self.stderr_chunks:
            self._pending_stderr += self.stderr_chunks.pop(0)

    def read_stdout(self, timeout: float) -> bytes:
        data, self._pending_stdout = self._pending_stdout, b""
        return data

    def read_stderr(self, timeout: float) -> bytes:
        data, self._pending_stderr = self._pending_stderr, b""
        return data


GENEROUS_LIMITS = ExecLimits(timeout_seconds=5, max_output_bytes=1_000)


def test_a_command_returns_its_output_apart_and_its_exit_code():
    connection = FakeExecConnection([b"host.json\n", b"orders.py\n"], [b"warning\n"], exit_code=2)

    result = collect_output(connection, GENEROUS_LIMITS)

    assert result.stdout == b"host.json\norders.py\n"
    assert result.stderr == b"warning\n"
    assert result.exit_code == 2
    assert not result.is_timed_out and not result.is_truncated


def test_a_command_running_past_the_limit_is_stopped_without_an_exit_code():
    connection = FakeExecConnection([b"started\n"])
    connection.never_ends = True

    result = collect_output(connection, ExecLimits(timeout_seconds=0.05, max_output_bytes=1_000))

    assert result.is_timed_out
    assert result.exit_code is None
    assert result.stdout == b"started\n"


def test_output_beyond_the_cap_is_cut_and_the_command_stopped():
    connection = FakeExecConnection([b"x" * 600, b"y" * 600])
    connection.never_ends = True

    result = collect_output(connection, ExecLimits(timeout_seconds=5, max_output_bytes=1_000))

    assert result.is_truncated
    assert result.exit_code is None
    assert result.stdout == b"x" * 600 + b"y" * 400
