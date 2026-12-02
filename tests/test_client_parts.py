"""The parts the memory client is made of: transport values, retry, recorder."""

import logging
from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.activity.recorder import Activity
from agent_pfc.core.client.recording import ActivityRecorder
from agent_pfc.core.client.retry import RetryPolicy
from agent_pfc.core.client.transport import TimedOut, TransportAnswer, Unreachable
from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.failures import Failure


@pytest.mark.parametrize("status", [99, 0, -1, 600, 10**30, True, "200", 200.0, None])
def test_transport_answer_refuses_a_bad_status(status: object) -> None:
    answer: Any = TransportAnswer
    assert_invalid("status", lambda: answer(status=status, body=b""))


@pytest.mark.parametrize("body", ["text", None, bytearray(b"x"), memoryview(b"x"), 7])
def test_transport_answer_refuses_a_body_that_is_not_bytes(body: object) -> None:
    answer: Any = TransportAnswer
    assert_invalid("body", lambda: answer(status=200, body=body))


def test_transport_answer_accepts_the_bounds_and_an_empty_body() -> None:
    for status in (100, 200, 599):
        assert TransportAnswer(status=status, body=b"").status == status


def test_retry_policy_has_the_defaults_and_accepts_the_bounds() -> None:
    assert (RetryPolicy().attempts, RetryPolicy().wait_seconds) == (3, 0.2)
    for attempts, wait in ((1, 0), (10, 10), (2, 0.0), (5, 10.0)):
        policy = RetryPolicy(attempts=attempts, wait_seconds=wait)
        assert (policy.attempts, policy.wait_seconds) == (attempts, wait)


@pytest.mark.parametrize("attempts", [0, 11, -1, 2.5, True, "3", None])
def test_retry_policy_refuses_bad_attempts(attempts: object) -> None:
    policy: Any = RetryPolicy
    assert_invalid("attempts", lambda: policy(attempts=attempts))


@pytest.mark.parametrize(
    "wait", [-0.1, 10.01, 11, float("nan"), float("inf"), True, "1", None, 10**400]
)
def test_retry_policy_refuses_bad_waits(wait: object) -> None:
    policy: Any = RetryPolicy
    assert_invalid("wait_seconds", lambda: policy(wait_seconds=wait))


def test_unreachable_and_timed_out_are_not_failures() -> None:
    for error in (Unreachable, TimedOut):
        assert issubclass(error, Exception)
        assert not issubclass(error, Failure)
    assert not issubclass(Unreachable, TimedOut)
    assert not issubclass(TimedOut, Unreachable)
    with pytest.raises(Unreachable):
        raise Unreachable("refused")
    with pytest.raises(TimedOut):
        raise TimedOut("slow")


class _FakeRecorder:
    def __init__(self) -> None:
        self.records: list[tuple[ActivityLevel, str, str]] = []

    def record(self, level: ActivityLevel, event: str, message: str) -> None:
        self.records.append((level, event, message))


def test_activity_record_and_a_fake_both_satisfy_the_recorder_interface() -> None:
    fake = _FakeRecorder()
    handler = logging.NullHandler()
    activity = Activity(handler)
    try:
        # Each assignment is checked by mypy: the class has the method.
        recorders: list[ActivityRecorder] = [fake, activity]
        for recorder in recorders:
            recorder.record(ActivityLevel.INFO, "event", "message")
    finally:
        activity.close()
    assert fake.records == [(ActivityLevel.INFO, "event", "message")]
