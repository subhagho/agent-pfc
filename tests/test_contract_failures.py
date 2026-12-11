"""Mapping a failed answer of the memory server to a shared failure."""

import pytest

from agent_pfc.core.common.contract_failures import (
    MAX_MESSAGE_CHARS,
    failure_for_status,
)
from agent_pfc.core.common.failures import FailureKind


def test_failure_for_status_keeps_a_named_kind_and_maps_the_rest() -> None:
    named = failure_for_status(404, "unknown_project", "no such project")
    assert named.kind is FailureKind.UNKNOWN_PROJECT
    assert named.message == "no such project"
    for kind in FailureKind:
        assert failure_for_status(400, kind.value, "x").kind is kind

    for unnamed in (None, "", "not_a_kind", "Unknown_Project"):
        failed = failure_for_status(500, unnamed, "boom")
        assert failed.kind is FailureKind.REQUEST_FAILED
        assert "500" in failed.message
        assert "boom" in failed.message


@pytest.mark.parametrize("status", [0, -1, 10**30, None, True, "500", 1.5, object()])
@pytest.mark.parametrize(
    "message", ["", "   ", "\0", None, 7, "boom", "\ud800", b"bytes"]
)
@pytest.mark.parametrize("kind_name", [None, "", "request_failed", "bogus", 3, b"x"])
def test_failure_for_status_never_raises(
    status: object, message: object, kind_name: object
) -> None:
    failure = failure_for_status(status, kind_name, message)
    assert isinstance(failure.kind, FailureKind)
    assert failure.message.strip()


def test_failure_for_status_survives_a_status_too_long_to_print() -> None:
    # Printing an integer of thousands of digits raises, so it is never printed.
    for status in (10**5000, -(10**5000)):
        failure = failure_for_status(status, None, "boom")
        assert failure.kind is FailureKind.REQUEST_FAILED
        assert "unknown status" in failure.message


class _HostileText(str):
    """Text whose own methods raise, as a value from another process might."""

    def strip(self, chars: str | None = None) -> str:
        raise RuntimeError("strip")

    def __eq__(self, other: object) -> bool:
        raise RuntimeError("eq")

    __hash__ = str.__hash__


def test_failure_for_status_survives_values_whose_methods_raise() -> None:
    hostile = _HostileText("unknown_project")
    for kind_name, message in ((hostile, "boom"), (None, hostile), (hostile, hostile)):
        failure = failure_for_status(500, kind_name, message)
        assert isinstance(failure.kind, FailureKind)
        assert failure.message.strip()


@pytest.mark.parametrize("kind_name", ["unknown_project", None])
def test_failure_for_status_cuts_a_long_message(kind_name: object) -> None:
    long = failure_for_status(500, kind_name, "x" * 5000)
    assert len(long.message) == MAX_MESSAGE_CHARS + 3
    assert long.message.endswith("x...")
    short = failure_for_status(500, "unknown_project", "x" * MAX_MESSAGE_CHARS)
    assert short.message == "x" * MAX_MESSAGE_CHARS
