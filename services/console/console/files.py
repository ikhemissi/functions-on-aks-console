"""An instance's files (P003-C02; design D4 of m3-debug-function-apps): directory listings with `find` and downloads
with `stat` and `base64`, each path given as an argument, never through a shell, so that a file name cannot run a
command. Browse and download only (D39): an instance's files are replaced at its next restart."""

import base64
import posixpath
from dataclasses import dataclass
from datetime import UTC, datetime

from console.instances import CommandResult

MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024
# find's %y: d directory, f regular file, l symbolic link, and so on.
ENTRY_TYPES = {"d": "directory", "f": "file", "l": "link"}
REGULAR_FILE_TYPES = ("regular file", "regular empty file")


class FileRefusedError(Exception):
    """The path cannot be listed or downloaded; the message is safe to show."""


@dataclass(frozen=True)
class FileEntry:
    name: str
    kind: str
    size: int
    modified: str

    @property
    def is_directory(self) -> bool:
        return self.kind == "directory"


def normalised_path(path: str) -> str:
    """An absolute path without `..` or doubled slashes; the instance resolves it as given."""
    if not path.startswith("/"):
        raise FileRefusedError("Give an absolute path, starting with /.")
    return posixpath.normpath(path).replace("//", "/")


def parent_of(path: str) -> str:
    return posixpath.dirname(path) or "/"


def listing_argv(directory: str) -> list[str]:
    # NUL ends each entry and the name comes last, so names with tabs or new lines stay whole. The escapes are for find
    # to expand: an exec argument cannot hold a NUL character itself.
    return ["find", directory, "-mindepth", "1", "-maxdepth", "1", "-printf", r"%y\t%s\t%T@\t%f\0"]


def parse_listing(output: bytes) -> list[FileEntry]:
    entries = []
    for record in output.split(b"\0"):
        if not record:
            continue
        kind, size, modified, name = record.decode("utf-8", errors="replace").split("\t", 3)
        entries.append(FileEntry(name, ENTRY_TYPES.get(kind, "other"), int(size), format_time(float(modified))))
    return sorted(entries, key=lambda entry: (not entry.is_directory, entry.name))


def format_time(seconds_since_epoch: float) -> str:
    return datetime.fromtimestamp(seconds_since_epoch, UTC).strftime("%Y-%m-%d %H:%M UTC")


def stat_argv(path: str) -> list[str]:
    return ["stat", "--printf", r"%F\t%s", "--", path]


def check_downloadable(stat_result: CommandResult) -> int:
    """The file's size, once `stat` shows a regular file within the limit."""
    if not stat_result.is_success:
        raise FileRefusedError(f"The file cannot be read: {stat_result.stderr_text().strip()}")
    file_type, _, size_text = stat_result.stdout_text().partition("\t")
    if file_type not in REGULAR_FILE_TYPES:
        raise FileRefusedError(f"Only regular files can be downloaded; this is a {file_type}.")
    size = int(size_text)
    if size > MAX_DOWNLOAD_BYTES:
        raise FileRefusedError(f"The file is {size / 1024 / 1024:.0f} MB; downloads are limited to 100 MB.")
    return size


def content_argv(path: str) -> list[str]:
    return ["base64", "-w", "0", "--", path]


def decode_content(content_result: CommandResult) -> bytes:
    if content_result.is_timed_out or content_result.is_truncated or not content_result.is_success:
        raise FileRefusedError("The file could not be read completely; try again.")
    return base64.b64decode(content_result.stdout)
