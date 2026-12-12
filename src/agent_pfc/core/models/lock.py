"""A lock on a file, held against other processes and released if one dies.

The file stays after the lock is released: removing it would let two holders
lock two different files of the same name.
"""

import errno
import os
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from agent_pfc.core.common.failures import Failure, FailureKind

# How Windows says another holder has the bytes: the C library sets one of these
# errno values, and the system call the winerror ERROR_LOCK_VIOLATION.
_HELD_ERRNOS = (errno.EACCES, errno.EDEADLK)
_LOCK_VIOLATION = 33


@contextmanager
def try_lock(path: Path, wait: float = 0.0, poll: float = 0.1) -> Iterator[bool]:
    """Lock `path`; yields False when another holder still has it after `wait`.

    Tries at once, then every `poll` seconds until `wait` seconds have passed, so
    a `wait` of 0 tries once. Raises invalid_configuration Failure for a `wait`
    or `poll` below 0, and OSError when the file cannot be opened or the locking
    call fails for a reason other than another holder.
    """
    require_seconds(wait)
    require_seconds(poll)
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        yield _lock_within(descriptor, wait, poll)
    finally:
        # Closing releases the lock.
        os.close(descriptor)


def require_seconds(seconds: float) -> float:
    """`seconds` if it can be a lock's wait or poll, which is 0 or more; an
    invalid_configuration Failure otherwise."""
    # Written this way round so that NaN, which would never time out, is refused.
    if not seconds >= 0:
        raise Failure(
            FailureKind.INVALID_CONFIGURATION,
            "a lock's wait and poll must be 0 or more",
        )
    return seconds


def take_unless_held(take: Callable[[], object]) -> bool:
    """Run `take`, a Windows locking call; False when another holder has the lock.

    Any other OSError is a fault and is raised, not reported as held.
    """
    try:
        take()
    except OSError as error:
        winerror = getattr(error, "winerror", None)
        if error.errno in _HELD_ERRNOS or winerror == _LOCK_VIOLATION:
            return False
        raise
    return True


def _lock_within(descriptor: int, wait: float, poll: float) -> bool:
    deadline = time.monotonic() + wait
    while not _lock(descriptor):
        left = deadline - time.monotonic()
        if left <= 0:
            return False
        time.sleep(min(poll, left))
    return True


if sys.platform == "win32":
    import msvcrt

    def _lock(descriptor: int) -> bool:
        return take_unless_held(
            lambda: msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        )

else:
    import fcntl

    def _lock(descriptor: int) -> bool:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True
