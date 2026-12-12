"""Telling whether a file is still the one that was looked at."""

import os
from dataclasses import dataclass
from pathlib import PurePath


@dataclass(frozen=True)
class FileIdentity:
    """Which file is at a path, and its size and time of last change.

    Two that differ are of different files, or of one that was changed. Equal ones
    do not prove the bytes are the same: a change that keeps the size and puts the
    modification time back is not seen.
    """

    device: int
    inode: int
    size: int
    modified_ns: int


def file_identity(path: PurePath) -> FileIdentity:
    """The identity of the file at `path`, following links; OSError if none."""
    found = os.stat(path)
    return FileIdentity(found.st_dev, found.st_ino, found.st_size, found.st_mtime_ns)
