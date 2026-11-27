"""The shared failure type."""

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind


def test_failure_kind_values_equal_contract_and_failure_reads_as_message() -> None:
    assert {kind.value for kind in FailureKind} == {
        "invalid_input",
        "invalid_configuration",
        "unknown_project",
        "server_unreachable",
        "incompatible_version",
        "request_failed",
        "backend_failed",
    }
    failure = Failure(FailureKind.UNKNOWN_PROJECT, "no project for /tmp/x")
    assert failure.kind is FailureKind.UNKNOWN_PROJECT
    assert failure.message == str(failure) == "no project for /tmp/x"


@pytest.mark.parametrize("message", ["", "  \n"])
def test_blank_message_is_a_programming_error(message: str) -> None:
    with pytest.raises(ValueError):
        Failure(FailureKind.INVALID_INPUT, message)


@pytest.mark.parametrize("kind", ["invalid_input", "other", None])
def test_unknown_kind_is_a_programming_error(kind: object) -> None:
    with pytest.raises(TypeError):
        Failure(kind, "something went wrong")  # type: ignore[arg-type]
