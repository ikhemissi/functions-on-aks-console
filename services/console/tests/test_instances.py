"""Running a command in an instance (P003-C01-AC3, design D1 and D3 of m3-debug-function-apps): output, exit code, the
time limit and the output cap, against a fake exec connection with the Kubernetes client's interface."""

from console import instances as instances_module
from console.instances import CommandFollower, ExecLimits, collect_output, follow_command

from .fake_instances import FakeCommandConnection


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


class RecordingFollower:
    """The page's side of a followed command: the chunks it got, and the signals sent to the process group, which
    reach the fake connection as a stop exec would."""

    def __init__(self, connection: FakeCommandConnection, is_stop_requested: bool = False):
        self.chunks: list[tuple[str, bytes]] = []
        self.signals: list[str] = []
        self.connection = connection
        self.is_stop_requested = is_stop_requested

    def send_signal(self, signal_name: str) -> None:
        self.signals.append(signal_name)
        self.connection.signal(signal_name)

    def as_follower(self) -> CommandFollower:
        return CommandFollower(
            on_output=lambda stream_name, data: self.chunks.append((stream_name, data)),
            is_stop_requested=lambda: self.is_stop_requested,
            send_signal=self.send_signal,
        )


def test_a_followed_command_passes_its_chunks_on_in_order_and_ends_with_its_exit_code():
    connection = FakeCommandConnection([b"one\n", b"two\n", b"three\n"], [b"warning\n"], exit_code=0)
    follower = RecordingFollower(connection)

    result = follow_command(connection, GENEROUS_LIMITS, follower.as_follower())

    assert follower.chunks == [
        ("stdout", b"one\n"),
        ("stderr", b"warning\n"),
        ("stdout", b"two\n"),
        ("stdout", b"three\n"),
    ]
    assert result.exit_code == 0
    assert follower.signals == []


def test_a_followed_command_past_the_limit_has_its_process_group_interrupted():
    connection = FakeCommandConnection([b"started\n"], [], exit_code=0, keeps_running=True)
    follower = RecordingFollower(connection)

    result = follow_command(
        connection, ExecLimits(timeout_seconds=0.05, max_output_bytes=1_000), follower.as_follower()
    )

    assert result.is_timed_out and result.exit_code is None
    assert follower.signals == ["INT"]


def test_a_followed_command_beyond_the_cap_is_cut_and_its_process_group_interrupted():
    connection = FakeCommandConnection([b"x" * 600, b"y" * 600], [], exit_code=0, keeps_running=True)
    follower = RecordingFollower(connection)

    result = follow_command(connection, ExecLimits(timeout_seconds=5, max_output_bytes=1_000), follower.as_follower())

    assert result.is_truncated and result.exit_code is None
    assert result.stdout == b"x" * 600 + b"y" * 400
    assert follower.signals == ["INT"]


def test_a_command_that_ignores_the_interrupt_is_killed_after_the_grace_period(monkeypatch):
    monkeypatch.setattr(instances_module, "STOP_GRACE_SECONDS", 0.05)
    connection = FakeCommandConnection([], [], exit_code=0, keeps_running=True, ignores_interrupt=True)
    follower = RecordingFollower(connection, is_stop_requested=True)

    result = follow_command(connection, GENEROUS_LIMITS, follower.as_follower())

    assert result.is_stopped and result.exit_code is None
    assert follower.signals == ["INT", "KILL"]
