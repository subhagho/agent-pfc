"""Activity files: one for each date and process, split at a size limit."""

import logging
import os
import re
import stat
import sys
import threading
from contextlib import suppress
from datetime import date, datetime
from pathlib import Path

# Readable and writable by their owner alone.
_FOLDER_MODE = 0o700
_FILE_MODE = 0o600

# The flags a platform lacks count as none. O_NOFOLLOW refuses a link,
# O_NONBLOCK keeps a pipe from stalling the process, and O_BINARY stops Windows
# changing line ends.
_APPEND_FLAGS = (
    os.O_WRONLY
    | os.O_APPEND
    | os.O_CREAT
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_BINARY", 0)
)

# Marks the thread that is writing to standard error.
_standard_error = threading.local()


class DatedFileHandler(logging.Handler):
    """Writes each record as a line of `process-date-processid[-number].jsonl`.

    Logging never stops the process. While a record cannot be written because of
    the file system, a warning or error goes to standard error as the same line, a
    lower record is dropped, and later records are tried in files again. A notice
    on standard error says when this starts, and says so again if it starts anew
    after a record has reached a file. Whatever writing to standard error itself
    logs is not written there again. The directory is checked, and made if
    missing, before every opening, and nothing is written through a link, into
    another user's folder or into anything but a file of this user with one name.
    A file name taken by anything else is passed over for the next number.

    The day never moves back: a record of an earlier day goes to the file of the
    current one. Files are kept for `keep_days` days, today counted as the first.

    Files, and every folder made here, are private to their owner. With `above`,
    both folders are agent-pfc's own and are made private if they were not; any
    other existing folder keeps its permissions.
    """

    def __init__(
        self,
        directory: Path,
        process: str,
        *,
        max_bytes: int,
        keep_days: int,
        above: Path | None = None,
    ) -> None:
        """`above` is a folder over `directory` that must pass the same checks."""
        super().__init__()
        self._folders = (directory,) if above is None else (above, directory)
        self._own_folders = above is not None
        self._directory = directory
        self._process = process
        self._max_bytes = max_bytes
        self._keep_days = keep_days
        # Only this process name's files, so that cleanup touches nothing else.
        self._dated_name = re.compile(
            rf"{re.escape(process)}-(\d{{4}}-\d\d-\d\d)-\d+(-\d+)?\.jsonl"
        )
        self._day = datetime.now().astimezone().date()
        self._number = 0
        # Whether a failure has been reported since a record last reached a file.
        self._failing = False
        try:
            self._prepare()
            self._delete_old_files()
        except OSError as error:
            self._report(error)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            line = (self.format(record) + "\n").encode("utf-8", "backslashreplace")
            day = datetime.fromtimestamp(record.created).astimezone().date()
        except RecursionError:
            raise
        except Exception:  # noqa: BLE001 - as the standard library's handlers do
            self.handleError(record)
            return
        try:
            self._prepare()
            # Records of two threads may arrive out of order around midnight.
            if day > self._day:
                self._day = day
                self._number = 0
                self._delete_old_files()
            self._append(self._file_with_room(len(line)), line)
        except OSError as error:
            self._report(error)
            if record.levelno >= logging.WARNING:
                _to_standard_error(line.decode("utf-8"))
        else:
            self._failing = False

    def _prepare(self) -> None:
        # Outermost first: nothing is made inside a folder that fails the checks.
        for folder in self._folders:
            _make_folder(folder)
            _require_own_folder(folder)
            if self._own_folders:
                _make_private(folder)

    def _file_with_room(self, size: int) -> Path:
        while True:
            number = f"-{self._number}" if self._number else ""
            name = f"{self._process}-{self._day.isoformat()}-{os.getpid()}{number}"
            path = self._directory / f"{name}.jsonl"
            try:
                found = path.lstat()
            except FileNotFoundError:
                return path
            # A line larger than the limit is written whole, into an empty file.
            used = found.st_size
            room = used == 0 or used + size <= self._max_bytes
            if room and _file_fault(found) is None:
                return path
            self._number += 1

    def _append(self, path: Path, line: bytes) -> None:
        """Adds the whole line to the file, or leaves the file as it was."""
        # Windows cannot refuse a link while opening, so it is looked for first.
        if path.is_symlink():
            raise PermissionError(f"{path} is a link")
        descriptor = os.open(path, _APPEND_FLAGS, _FILE_MODE)
        try:
            size = _require_own_file(descriptor, path)
            try:
                rest = memoryview(line)
                while rest:
                    rest = rest[os.write(descriptor, rest) :]
            except OSError:
                # Half a line would spoil the next one too.
                try:
                    os.ftruncate(descriptor, size)
                except OSError:
                    self._number += 1
                raise
        finally:
            os.close(descriptor)

    def _delete_old_files(self) -> None:
        for path in self._directory.iterdir():
            match = self._dated_name.fullmatch(path.name)
            if match is None:
                continue
            # A file that cannot be deleted, or has no real date, is left.
            with suppress(OSError, ValueError):
                if (self._day - date.fromisoformat(match[1])).days >= self._keep_days:
                    path.unlink()

    def _report(self, error: OSError) -> None:
        if self._failing:
            return
        self._failing = True
        _to_standard_error(
            f"agent-pfc: cannot write activity logs in {self._directory}: {error}\n"
        )


def _to_standard_error(line: str) -> None:
    # Standard error may be sent back into logging. Writing what that logs would
    # come here again, without end.
    if sys.stderr is None or getattr(_standard_error, "writing", False):
        return
    _standard_error.writing = True
    try:
        # It may refuse.
        with suppress(OSError, ValueError):
            sys.stderr.write(line)
    finally:
        _standard_error.writing = False


def _make_folder(folder: Path) -> None:
    """Makes the folder and any missing above it, each private to its owner."""
    # mkdir's own `parents` gives the folders above the ordinary permissions.
    try:
        folder.mkdir(mode=_FOLDER_MODE, exist_ok=True)
    except FileNotFoundError:
        if folder.parent == folder:
            raise
        _make_folder(folder.parent)
        folder.mkdir(mode=_FOLDER_MODE, exist_ok=True)


def _require_own_folder(folder: Path) -> None:
    if folder.is_symlink() or folder.is_junction():
        raise PermissionError(f"{folder} is a link")
    # Windows records no owner this way.
    user = getattr(os, "geteuid", None)
    if user is not None and folder.lstat().st_uid != user():
        raise PermissionError(f"{folder} belongs to another user")


def _make_private(folder: Path) -> None:
    # Windows has no such permissions to set.
    if hasattr(os, "geteuid") and stat.S_IMODE(folder.lstat().st_mode) & 0o077:
        folder.chmod(_FOLDER_MODE)


def _require_own_file(descriptor: int, path: Path) -> int:
    """The size of the opened file, which must be this user's, under one name."""
    found = os.fstat(descriptor)
    fault = _file_fault(found)
    if fault:
        raise PermissionError(f"{path} {fault}")
    return found.st_size


def _file_fault(found: os.stat_result) -> str | None:
    """Why this is not a file of this user under one name, or None if it is."""
    if stat.S_ISLNK(found.st_mode) or found.st_nlink > 1:
        return "is a link"
    if not stat.S_ISREG(found.st_mode):
        return "is not a regular file"
    user = getattr(os, "geteuid", None)
    if user is not None and found.st_uid != user():
        return "belongs to another user"
    return None
