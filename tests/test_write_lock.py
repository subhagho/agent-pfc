"""The fair, blocking write lock. Threads are ordered with events, not sleeps."""

import ast
import threading
from collections.abc import Callable
from pathlib import Path

import pytest

import agent_pfc.core.utils.write_lock as write_lock
from agent_pfc.core.utils.failures import Failure, FailureKind
from agent_pfc.core.utils.write_lock import WriteLock

LONG = 1000.0
JOIN = 10.0


class Worker:
    """A thread that asks for the lock, and says when it holds it and when it is done."""

    def __init__(self, lock: WriteLock, name: str, order: list[str], timeout: float = LONG):
        self.name = name
        self.holds = threading.Event()
        self.finish = threading.Event()
        self.failure: Failure | None = None
        self._lock, self._order, self._timeout = lock, order, timeout
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self, expect_waiting: int) -> None:
        self.thread.start()
        wait_until(lambda: self._lock.waiting == expect_waiting or self.holds.is_set())

    def _run(self) -> None:
        try:
            with self._lock.hold(self._timeout):
                self._order.append(self.name)
                self.holds.set()
                assert self.finish.wait(JOIN)
        except Failure as failure:
            self.failure = failure

    def done(self) -> None:
        self.finish.set()
        self.thread.join(JOIN)
        assert not self.thread.is_alive()


def wait_until(condition: Callable[[], bool]) -> None:
    """Wait for a state, not for a time: each turn waits on an event, up to a bound."""
    gate = threading.Event()
    for _ in range(100_000):
        if condition():
            return
        gate.wait(0.001)
    raise AssertionError("the state never came")


def test_waiters_go_ahead_in_arrival_order() -> None:
    lock = WriteLock()
    order: list[str] = []
    with lock.hold(LONG):
        b, c = Worker(lock, "B", order), Worker(lock, "C", order)
        b.start(expect_waiting=1)
        c.start(expect_waiting=2)
        assert order == []
    assert b.holds.wait(JOIN)
    assert not c.holds.is_set()
    b.done()
    assert c.holds.wait(JOIN)
    c.done()
    assert order == ["B", "C"]


def test_holder_that_asks_again_queues_behind_waiters() -> None:
    lock = WriteLock()
    order: list[str] = []
    b = Worker(lock, "B", order)
    with lock.hold(LONG):
        b.start(expect_waiting=1)
    # A released and asks again at once, with B's turn not yet taken.
    a_again = Worker(lock, "A", order)
    a_again.start(expect_waiting=1)
    assert b.holds.wait(JOIN)
    assert not a_again.holds.is_set()
    b.done()
    assert a_again.holds.wait(JOIN)
    a_again.done()
    assert order == ["B", "A"]


class Clock:
    """A clock the test moves, so that a limit passes without anyone waiting."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = 0.0
        monkeypatch.setattr(write_lock, "monotonic", lambda: self.now)

    def pass_time(self, lock: WriteLock, seconds: float) -> None:
        self.now += seconds
        with lock._condition:
            lock._condition.notify_all()


def test_waiter_past_its_timeout_fails_leaves_the_queue_and_the_rest_keep_their_places(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock, lock = Clock(monkeypatch), WriteLock()
    order: list[str] = []
    with lock.hold(LONG):
        b = Worker(lock, "B", order)
        c = Worker(lock, "C", order, timeout=10)
        d = Worker(lock, "D", order)
        b.start(expect_waiting=1)
        c.start(expect_waiting=2)
        d.start(expect_waiting=3)
        clock.pass_time(lock, 100)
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
    lock = WriteLock()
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
    lock = WriteLock()
    order: list[str] = []
    b = Worker(lock, "B", order)
    with pytest.raises(RuntimeError):
        with lock.hold(LONG):
            b.start(expect_waiting=1)
            raise RuntimeError("the write failed")
    assert b.holds.wait(JOIN)
    b.done()
    assert order == ["B"]
    with lock.hold(0):
        pass


def test_a_turn_and_a_timeout_together_never_lose_the_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock, lock = Clock(monkeypatch), WriteLock()
    order: list[str] = []
    # The turn comes first, when the limit has also passed: the waiter holds.
    holder = Worker(lock, "A", order)
    holder.start(expect_waiting=0)
    assert holder.holds.wait(JOIN)
    late = Worker(lock, "B", order, timeout=10)
    late.start(expect_waiting=1)
    clock.now += 100
    holder.done()
    assert late.holds.wait(JOIN)
    assert late.failure is None
    late.done()
    # The limit comes first: the waiter fails, and the lock is still free for the next.
    holder = Worker(lock, "C", order)
    holder.start(expect_waiting=0)
    assert holder.holds.wait(JOIN)
    expired = Worker(lock, "D", order, timeout=10)
    expired.start(expect_waiting=1)
    clock.pass_time(lock, 100)
    expired.thread.join(JOIN)
    assert expired.failure is not None
    holder.done()
    with lock.hold(0):
        assert lock.waiting == 0
    assert order == ["A", "B", "C"]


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
        "agent_pfc.core.utils.failures",
    }
