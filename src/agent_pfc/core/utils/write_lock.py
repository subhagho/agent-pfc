"""A fair lock that blocks for a limited time, for the one writer of a store.

It knows nothing of stores and does no input or output. Waiters go ahead in the
order they asked, a holder that asks again queues behind the waiters already
there, and a waiter past its limit leaves the queue without holding anything.

It imports only the standard library. A request it cannot grant fails with the
error that its owner's `failure` function makes from a message, so the lock knows
no failure type of the project: the store passes the one it reports.
"""

import threading
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from time import monotonic

# What a failure names, so a caller can tell which lock it waited for.
_NAME = "store.writer"


class WriteLock:
    """One lock, first come first served, with a wait limit; not re-entrant."""

    def __init__(self, failure: Callable[[str], Exception]) -> None:
        # Makes the error for a request the lock cannot grant, from its message.
        self._failure = failure
        self._condition = threading.Condition()
        # Tickets of the waiters, in the order they asked.
        self._queue: deque[object] = deque()
        self._holder: int | None = None

    @property
    def waiting(self) -> int:
        """How many callers are waiting for their turn."""
        with self._condition:
            return len(self._queue)

    @contextmanager
    def hold(self, timeout_seconds: float) -> Iterator[None]:
        """The caller is the only holder inside; leaving, however, releases it."""
        self._acquire(timeout_seconds)
        try:
            yield
        finally:
            self._release()

    def _acquire(self, timeout_seconds: float) -> None:
        caller = threading.get_ident()
        deadline = monotonic() + timeout_seconds
        ticket = object()
        with self._condition:
            if self._holder == caller:
                raise self._failure(
                    f"{_NAME} is held by this thread, and the lock is not re-entrant"
                )
            self._queue.append(ticket)
            # Tell an observer waiting on the queue that a caller has joined it.
            self._condition.notify_all()
            try:
                waited = False
                while True:
                    remaining = deadline - monotonic()
                    expired = remaining <= 0
                    # A caller that arrives finds the lock free and takes it. One
                    # that waited and is past its limit fails, even when its turn
                    # has come: the limit is a limit, and the next waiter is next.
                    if (
                        self._holder is None
                        and self._queue[0] is ticket
                        and not (waited and expired)
                    ):
                        break
                    if expired:
                        raise self._failure(
                            f"{_NAME} was not free within the wait limit"
                        )
                    waited = True
                    # A limit longer than the platform can wait is waited in parts.
                    self._condition.wait(min(remaining, threading.TIMEOUT_MAX))
                self._holder = caller
            finally:
                self._queue.remove(ticket)
                # A waiter that left may have been the one the others waited for.
                self._condition.notify_all()

    def _release(self) -> None:
        with self._condition:
            self._holder = None
            self._condition.notify_all()
