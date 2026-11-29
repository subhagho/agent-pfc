"""Activity files: one for each date and process, split at a size limit."""

import logging
import os
import re
import sys
from contextlib import suppress
from datetime import date, datetime
from pathlib import Path


class DatedFileHandler(logging.Handler):
    """Writes each record as a line of `process-date-processid[-number].jsonl`.

    Logging never stops the process: a directory or file that cannot be used is
    reported once on standard error, the record is dropped and later records are
    tried again. The directory is checked, and made if missing, before every
    opening, and nothing is written through a link or into another user's folder.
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
        self._reported = False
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
            if day != self._day:
                self._day = day
                self._number = 0
                self._delete_old_files()
            with self._file_with_room(len(line)).open("ab") as file:
                file.write(line)
        except OSError as error:
            self._report(error)

    def _prepare(self) -> None:
        # Outermost first: nothing is made inside a folder that fails the checks.
        for folder in self._folders:
            folder.mkdir(parents=True, exist_ok=True)
            _require_own_folder(folder)

    def _file_with_room(self, size: int) -> Path:
        while True:
            number = f"-{self._number}" if self._number else ""
            name = f"{self._process}-{self._day.isoformat()}-{os.getpid()}{number}"
            path = self._directory / f"{name}.jsonl"
            try:
                used = path.stat().st_size
            except FileNotFoundError:
                return path
            # A line larger than the limit is written whole, into an empty file.
            if used == 0 or used + size <= self._max_bytes:
                return path
            self._number += 1

    def _delete_old_files(self) -> None:
        for path in self._directory.iterdir():
            match = self._dated_name.fullmatch(path.name)
            if match is None:
                continue
            # A file that cannot be deleted, or has no real date, is left.
            with suppress(OSError, ValueError):
                if (self._day - date.fromisoformat(match[1])).days > self._keep_days:
                    path.unlink()

    def _report(self, error: OSError) -> None:
        if self._reported:
            return
        self._reported = True
        # There may be no standard error to write to.
        if sys.stderr is not None:
            with suppress(OSError, ValueError):
                sys.stderr.write(
                    f"agent-pfc: cannot write activity logs in "
                    f"{self._directory}: {error}\n"
                )


def _require_own_folder(folder: Path) -> None:
    if folder.is_symlink() or folder.is_junction():
        raise PermissionError(f"{folder} is a link")
    # Windows records no owner this way.
    user = getattr(os, "geteuid", None)
    if user is not None and folder.lstat().st_uid != user():
        raise PermissionError(f"{folder} belongs to another user")
