"""The file lock: its bounded wait, and what counts as held by another."""

import errno
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.models import lock as lock_module
from agent_pfc.core.models.lock import take_unless_held, try_lock


class FakeClock:
    """Stands in for the time module: sleeping only moves the clock."""

    def __init__(self) -> None:
        self.now = 100.0
        self.slept: list[float] = []
        self.on_sleep = lambda: None

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds
        self.on_sleep()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeClock]:
    fake = FakeClock()
    monkeypatch.setattr(lock_module, "time", fake)
    yield fake


def test_with_no_wait_a_held_lock_is_tried_once(
    tmp_path: Path, clock: FakeClock
) -> None:
    path = tmp_path / "a.lock"
    with try_lock(path) as first:
        with try_lock(path) as second:
            assert first is True
            assert second is False
    assert clock.slept == []


def test_try_lock_waits_for_a_holder_and_yields_false_when_the_wait_runs_out(
    tmp_path: Path, clock: FakeClock
) -> None:
    path = tmp_path / "a.lock"
    with try_lock(path):
        with try_lock(path, wait=1.0, poll=0.4) as held:
            assert held is False
    # Every poll seconds, the last sleep cut to what is left of the wait.
    assert clock.slept == pytest.approx([0.4, 0.4, 0.2])


def test_a_lock_let_go_within_the_wait_is_taken(
    tmp_path: Path, clock: FakeClock
) -> None:
    path = tmp_path / "a.lock"
    holder = try_lock(path)
    assert holder.__enter__() is True

    def let_go_on_the_second_sleep() -> None:
        if len(clock.slept) == 2:
            holder.__exit__(None, None, None)

    clock.on_sleep = let_go_on_the_second_sleep
    with try_lock(path, wait=5.0, poll=0.5) as held:
        assert held is True
    assert clock.slept == [0.5, 0.5]


def test_the_wait_is_real_time(tmp_path: Path) -> None:
    path = tmp_path / "a.lock"
    with try_lock(path):
        before = lock_module.time.monotonic()
        with try_lock(path, wait=0.05, poll=0.01) as held:
            assert held is False
        assert lock_module.time.monotonic() - before >= 0.04


def test_the_lock_is_released_when_the_block_ends_however_it_ends(
    tmp_path: Path,
) -> None:
    path = tmp_path / "a.lock"
    with pytest.raises(RuntimeError), try_lock(path):
        raise RuntimeError("boom")
    with try_lock(path) as held:
        assert held is True
    with try_lock(path) as again:
        assert again is True


@pytest.mark.parametrize(
    ("wait", "poll"), [(-1.0, 0.1), (0.0, -0.1), (float("nan"), 0.1)]
)
def test_a_wait_or_poll_below_zero_is_refused(
    tmp_path: Path, wait: float, poll: float
) -> None:
    path = tmp_path / "a.lock"
    with pytest.raises(Failure) as raised, try_lock(path, wait, poll):
        pass
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert not path.exists()


def failing(
    number: int, winerror: int | None = None
) -> tuple[OSError, Callable[[], None]]:
    """An OSError as Windows would raise it, and a locking call that raises it."""
    error = OSError(number, "secret text")
    if winerror is not None:
        setattr(error, "winerror", winerror)

    def take() -> None:
        raise error

    return error, take


def test_a_locking_call_that_works_takes_the_lock() -> None:
    assert take_unless_held(lambda: None) is True


@pytest.mark.parametrize(
    ("number", "winerror"),
    [(errno.EACCES, None), (errno.EDEADLK, None), (errno.EINVAL, 33)],
)
def test_contention_is_reported_as_held_by_another(
    number: int, winerror: int | None
) -> None:
    _, take = failing(number, winerror)
    assert take_unless_held(take) is False


@pytest.mark.parametrize(
    ("number", "winerror"),
    [
        (errno.EPERM, None),
        (errno.EBADF, None),
        (errno.EINVAL, None),
        (errno.ENOSPC, None),
        (errno.EINVAL, 32),
    ],
)
def test_only_lock_contention_errors_are_reported_as_held_by_another(
    number: int, winerror: int | None
) -> None:
    error, take = failing(number, winerror)
    with pytest.raises(OSError) as raised:
        take_unless_held(take)
    assert raised.value is error
