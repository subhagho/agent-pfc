"""The one form a path is registered and looked up in.

The only module of this package that reads the file system. The identity rules
compare paths as text, so a caller makes each path canonical before using them.
"""

import os
from functools import lru_cache
from pathlib import PurePath

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_text


def canonical_path(path: str) -> str:
    """`path` with links resolved and each name spelled as it is stored.

    The path need not exist. What is missing or cannot be read keeps the
    spelling given.
    """
    if not PurePath(require_text("path", path)).is_absolute():
        raise Failure(FailureKind.INVALID_INPUT, "path must be absolute")
    try:
        resolved = _without_links(path)
    except OSError:
        # Left as given: dropping a '..' here could name another folder.
        resolved = path
    except RecursionError:
        # realpath recurses once for each link in a chain.
        raise Failure(
            FailureKind.INVALID_INPUT, "path follows too many links"
        ) from None
    # A name on disk need not be usable text.
    return require_text("path", _as_stored(PurePath(resolved)))


def _without_links(path: str) -> str:
    """`path` with links resolved, and '..' applying to a link's target."""
    parts = PurePath(path).parts
    current = parts[0]
    for part in parts[1:]:
        # Resolved before each '..': on Windows, realpath would otherwise
        # remove '..' as text, along with the link before it.
        if part == "..":
            current = os.path.dirname(os.path.realpath(current))
        else:
            current = os.path.join(current, part)
    return os.path.realpath(current)


def _as_stored(path: PurePath) -> str:
    """`path`, with each part spelled as its parent directory stores it."""
    current = path.anchor
    if current[1:2] == ":":
        current = current[0].upper() + current[1:]
    for index in range(1, len(path.parts)):
        part = path.parts[index]
        try:
            wanted = os.lstat(os.path.join(current, part))
        except OSError:
            # Nothing below can be looked up either.
            return os.path.join(current, *path.parts[index:])
        current = os.path.join(current, _stored_name(current, part, wanted))
    return current


def _stored_name(parent: str, part: str, wanted: os.stat_result) -> str:
    """The name in `parent` of the file `wanted`, which was found as `part`."""
    try:
        folder = os.stat(parent)
        names = _names(parent, folder.st_dev, folder.st_ino, folder.st_mtime_ns)
    except OSError:
        return part
    if part in names:
        return part
    # A volume that ignores case finds a file by a name it does not store.
    # Names differing only in case are tried first: hard links share a file.
    folded = part.casefold()
    for name in sorted(names, key=lambda name: (name.casefold() != folded, name)):
        try:
            found = os.lstat(os.path.join(parent, name))
        except OSError:
            continue
        if os.path.samestat(found, wanted):
            return name
    return part


# Paths share their parents, and listing a large folder once for each is slow.
@lru_cache(maxsize=128)
def _names(parent: str, device: int, inode: int, modified: int) -> tuple[str, ...]:
    """The names in `parent`, listed again only once the folder has changed."""
    return tuple(os.listdir(parent))
