"""The fair, blocking write lock. Threads are ordered with events, not sleeps."""

import ast
import threading
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path

import pytest

import agent_pfc.core.utils.write_lock as write_lock
from agent_pfc.core.utils.failures import Failure, FailureKind
from agent_pfc.core.utils.write_lock import WriteLock

LONG = 1000.0
JOIN = 10.0


def fail(message: str) -> Failure:
    """What the store passes the lock: the failure it reports for a lock error."""
    return Failure(FailureKind.BACKEND_FAILED, message)


class Worker:
    """A thread that asks for the lock and says when it holds it and when it is done.

    With `again`, the same thread asks a second time as soon as it has released.
    """

    def __init__(
        self,
        lock: WriteLock,
        name: str,
        order: list[str],
        timeout: float = LONG,
        again: bool = False,
    ):
        self.name = name
        self.holds = threading.Event()
        self.finish = threading.Event()
        self.holds_again = threading.Event()
        self.finish_again = threading.Event()
        self.failure: Failure | None = None
        self._lock, self._order, self._timeout = lock, order, timeout
        self._again = again
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self, queued: int | None = None) -> None:
        """Start the thread; with `queued`, return once that many callers wait."""
        self.thread.start()
        if queued is None:
            assert self.holds.wait(JOIN)
        else:
            wait_for_waiting(self._lock, queued)

    def _run(self) -> None:
        try:
            with self._lock.hold(self._timeout):
                self._order.append(self.name)
                self.holds.set()
                assert self.finish.wait(JOIN)
            if self._again:
                with self._lock.hold(self._timeout):
                    self._order.append(self.name)
                    self.holds_again.set()
                    assert self.finish_again.wait(JOIN)
        except Failure as failure:
            self.failure = failure

    def done(self) -> None:
        self.finish.set()
        self.finish_again.set()
        self.thread.join(JOIN)
        assert not self.thread.is_alive()


def wait_for_waiting(lock: WriteLock, count: int) -> None:
    """Block on the lock's own condition until exactly `count` callers wait."""
    with lock._condition:
        assert lock._condition.wait_for(lambda: len(lock._queue) == count, JOIN)


def test_waiters_go_ahead_in_arrival_order() -> None:
    lock = WriteLock(fail)
    order: list[str] = []
    a = Worker(lock, "A", order, again=True)
    a.start()
    b, c = Worker(lock, "B", order), Worker(lock, "C", order)
    b.start(queued=1)
    c.start(queued=2)
    assert order == ["A"]
    # A releases and, at once, asks again from the same thread: B and C go first.
    a.finish.set()
    assert b.holds.wait(JOIN)
    # A is back in the queue behind C, observed on the lock, before B lets go.
    wait_for_waiting(lock, 2)
    assert not c.holds.is_set() and not a.holds_again.is_set()
    b.done()
    assert c.holds.wait(JOIN)
    assert not a.holds_again.is_set()
    c.done()
    assert a.holds_again.wait(JOIN)
    a.done()
    assert order == ["A", "B", "C", "A"]


def test_holder_that_asks_again_queues_behind_waiters() -> None:
    lock = WriteLock(fail)
    order: list[str] = []
    holder = Worker(lock, "A", order, again=True)
    holder.start()
    waiter = Worker(lock, "B", order)
    waiter.start(queued=1)
    # The same thread releases and asks again, with B's turn possibly not yet
    # taken: the second request waits behind B either way.
    holder.finish.set()
    assert waiter.holds.wait(JOIN)
    # The holder is back in the queue behind B, observed on the lock.
    wait_for_waiting(lock, 1)
    assert not holder.holds_again.is_set()
    waiter.done()
    assert holder.holds_again.wait(JOIN)
    holder.done()
    assert order == ["A", "B", "A"]


class Clock:
    """A clock the test moves, so that a limit passes without anyone waiting.

    It also records, for each thread, whether the lock was free at each reading,
    so a test can show that a waiter judged its limit when its turn had come.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch, lock: WriteLock) -> None:
        self.now = 0.0
        self.lock_was_free: dict[int | None, list[bool]] = {}
        self._lock = lock
        monkeypatch.setattr(write_lock, "monotonic", self._read)

    def _read(self) -> float:
        free = self._lock._holder is None
        self.lock_was_free.setdefault(threading.current_thread().ident, []).append(free)
        return self.now

    def pass_time(self, seconds: float) -> None:
        self.now += seconds
        with self._lock._condition:
            self._lock._condition.notify_all()


def test_waiter_past_its_timeout_fails_leaves_the_queue_and_the_rest_keep_their_places(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lock = WriteLock(fail)
    clock = Clock(monkeypatch, lock)
    order: list[str] = []
    with lock.hold(LONG):
        b = Worker(lock, "B", order)
        c = Worker(lock, "C", order, timeout=10)
        d = Worker(lock, "D", order)
        b.start(queued=1)
        c.start(queued=2)
        d.start(queued=3)
        clock.pass_time(100)
        c.thread.join(JOIN)
        assert c.failure is not None
        assert c.failure.kind is FailureKind.BACKEND_FAILED
        assert c.failure.message.startswith("store.writer ")
        assert lock.waiting == 2
    assert b.holds.wait(JOIN)
    assert not d.holds.is_set()
    b.done()
    assert d.holds.wait(JOIN)
    d.done()
    assert order == ["B", "D"]
    with lock.hold(0):
        assert lock.waiting == 0


def test_request_from_the_holding_thread_fails_at_once() -> None:
    lock = WriteLock(fail)
    with lock.hold(LONG):
        with pytest.raises(Failure) as raised:
            with lock.hold(LONG):
                raise AssertionError("a second request must not get in")
        assert raised.value.kind is FailureKind.BACKEND_FAILED
        assert raised.value.message.startswith("store.writer ")
        # The holder is not disturbed: another thread still cannot take it.
        other = Worker(lock, "other", [], timeout=0)
        other.thread.start()
        other.thread.join(JOIN)
        assert other.failure is not None
        assert lock.waiting == 0
    with lock.hold(0):
        pass


def test_leaving_by_an_exception_releases_the_lock_for_the_next_waiter() -> None:
    lock = WriteLock(fail)
    order: list[str] = []
    b = Worker(lock, "B", order)
    with pytest.raises(RuntimeError):
        with lock.hold(LONG):
            b.start(queued=1)
            raise RuntimeError("the write failed")
    assert b.holds.wait(JOIN)
    b.done()
    assert order == ["B"]
    with lock.hold(0):
        pass


def test_a_turn_and_a_timeout_together_never_lose_the_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lock = WriteLock(fail)
    clock = Clock(monkeypatch, lock)
    order: list[str] = []
    # The turn comes within the limit: the waiter holds and does not fail.
    first = Worker(lock, "A", order)
    first.start()
    in_time = Worker(lock, "B", order, timeout=10)
    in_time.start(queued=1)
    first.done()
    assert in_time.holds.wait(JOIN)
    assert in_time.failure is None
    in_time.done()
    # The turn and the limit come together: the waiter fails, never holds, and
    # the turn goes on to the next waiter, so the lock is not lost.
    holding = ExitStack()
    holding.enter_context(lock.hold(LONG))
    order.append("C")
    late = Worker(lock, "D", order, timeout=10)
    late.start(queued=1)
    next_in_line = Worker(lock, "E", order)
    next_in_line.start(queued=2)
    # The condition's lock can be taken again by this thread, and no waiter can
    # look at the lock until it is let go: the time passes and the lock is
    # released as one step.
    with lock._condition:
        clock.now += 100
        holding.close()
    late.thread.join(JOIN)
    assert late.failure is not None and not late.holds.is_set()
    # Its last look found the lock free and its limit passed: both together.
    assert clock.lock_was_free[late.thread.ident][-1] is True
    assert next_in_line.holds.wait(JOIN)
    next_in_line.done()
    assert order == ["A", "B", "C", "E"]
    with lock.hold(0):
        assert lock.waiting == 0


def test_a_limit_longer_than_the_platform_can_wait_is_waited_in_parts() -> None:
    lock = WriteLock(fail)
    order: list[str] = []
    holder = Worker(lock, "A", order)
    holder.start()
    # A whole number of seconds that StoreSettings accepts, past what one wait can
    # take: the waiter queues, and goes ahead when the holder lets go.
    waiter = Worker(lock, "B", order, timeout=threading.TIMEOUT_MAX * 10)
    waiter.start(queued=1)
    holder.done()
    assert waiter.holds.wait(JOIN)
    waiter.done()
    assert waiter.failure is None
    assert order == ["A", "B"]


def test_the_error_is_the_one_the_owner_makes_from_the_message() -> None:
    class Mine(Exception):
        pass

    lock = WriteLock(Mine)
    with lock.hold(LONG):
        with pytest.raises(Mine, match="^store.writer "):
            with lock.hold(LONG):
                raise AssertionError("a second request must not get in")
    with lock.hold(0):
        assert lock.waiting == 0


def test_the_module_imports_nothing_from_the_project() -> None:
    tree = ast.parse(Path(write_lock.__file__).read_text(encoding="utf-8"))
    imported = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    } | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert imported <= {
        "threading",
        "collections",
        "collections.abc",
        "contextlib",
        "time",
    }
