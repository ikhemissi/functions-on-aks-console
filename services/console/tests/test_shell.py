"""The console's command script (P003-C01-AC3, AC5; design D2 and D3 of console-streamed-output): its own process group,
its process id behind a marker on stderr, taken out of the output, and the fallback for an image without `setsid`."""

import shutil
import subprocess

import pytest

from console import shell
from console.instances import CommandResult

MARKED_PROCESS_ID = shell.PROCESS_MARKER + b"4242" + shell.PROCESS_MARKER


def collected_by(marked: shell.MarkedOutput) -> list[tuple[str, bytes]]:
    passed_on: list[tuple[str, bytes]] = []
    marked.forward = lambda stream_name, data: passed_on.append((stream_name, data))
    return passed_on


def test_the_script_writes_its_process_id_then_runs_the_command_from_the_console_directory():
    script = shell.command_script("/home/site/wwwroot", "ls -la")

    assert script == "printf '\\036%s\\036' \"$$\" >&2; cd /home/site/wwwroot && ls -la"
    assert "\x00" not in script and "\x1e" not in script


def test_the_script_is_given_as_an_argument_to_a_shell_in_its_own_process_group():
    argv = shell.grouped_command_argv("/tmp", "tail -f app.log")

    assert argv == [
        "/bin/sh",
        "-c",
        'exec setsid -w /bin/sh -c "$1"',
        "sh",
        shell.command_script("/tmp", "tail -f app.log"),
    ]


def test_the_stop_commands_signal_the_process_group_with_the_shells_kill():
    assert shell.stop_argv("-4242", "INT") == ["/bin/sh", "-c", "kill -INT -4242"]
    assert shell.stop_argv("-4242", "KILL") == ["/bin/sh", "-c", "kill -KILL -4242"]


def test_the_marker_is_taken_out_of_the_output_and_names_the_process_group():
    marked = shell.MarkedOutput(forward=None, is_process_group=True)
    passed_on = collected_by(marked)

    marked.add("stdout", b"first\n")
    marked.add("stderr", MARKED_PROCESS_ID + b"warning\n")
    marked.add("stdout", b"second\n")
    result = marked.finish(CommandResult(stdout=b"", stderr=b"", exit_code=0))

    assert marked.process_target == "-4242"
    assert passed_on == [("stdout", b"first\n"), ("stderr", b"warning\n"), ("stdout", b"second\n")]
    assert result.stdout == b"first\nsecond\n"
    assert result.stderr == b"warning\n"


def test_setsids_note_about_its_killed_child_is_not_shown():
    marked = shell.MarkedOutput(forward=None, is_process_group=True)
    passed_on = collected_by(marked)

    marked.add("stderr", MARKED_PROCESS_ID + b"partial line\n")
    marked.add("stderr", b"setsid: child 3336 did not exit normally: No such file or directory\n")
    result = marked.finish(CommandResult(stdout=b"", stderr=b"", exit_code=None, is_stopped=True))

    assert passed_on == [("stderr", b"partial line\n")]
    assert result.stderr == b"partial line\n"


def test_a_marker_without_digits_gives_no_process_to_stop():
    marked = shell.MarkedOutput(forward=None, is_process_group=True)
    collected_by(marked)

    marked.add("stderr", shell.PROCESS_MARKER + b"1; reboot" + shell.PROCESS_MARKER)

    assert marked.process_target is None


def test_a_shell_exiting_with_127_before_the_marker_means_setsid_is_missing():
    marked = shell.MarkedOutput(forward=None, is_process_group=True)
    passed_on = collected_by(marked)

    marked.add("stderr", b"sh: 1: exec: setsid: not found\n")
    missing = CommandResult(stdout=b"", stderr=b"", exit_code=shell.SETSID_MISSING_EXIT_CODE)

    assert marked.is_setsid_missing(missing)
    assert passed_on == []


def test_a_command_not_found_after_the_marker_is_not_taken_for_a_missing_setsid():
    marked = shell.MarkedOutput(forward=None, is_process_group=True)
    collected_by(marked)

    marked.add("stderr", MARKED_PROCESS_ID + b"sh: nope: not found\n")
    not_found = CommandResult(stdout=b"", stderr=b"", exit_code=shell.SETSID_MISSING_EXIT_CODE)

    assert not marked.is_setsid_missing(not_found)


def test_without_setsid_the_stop_targets_the_commands_shell_alone():
    marked = shell.MarkedOutput(forward=None, is_process_group=False)
    collected_by(marked)

    marked.add("stderr", MARKED_PROCESS_ID)

    assert marked.process_target == "4242"


@pytest.mark.skipif(shutil.which("setsid") is None, reason="setsid is not installed here")
def test_the_script_runs_in_sh_as_the_leader_of_its_own_process_group():
    argv = shell.grouped_command_argv("/", "ps -o pgid= -p $$")

    completed = subprocess.run(argv, capture_output=True, timeout=10, check=True)

    marker, process_id, rest = completed.stderr.split(shell.PROCESS_MARKER)
    assert marker == b"" and rest == b""
    assert completed.stdout.strip() == process_id
