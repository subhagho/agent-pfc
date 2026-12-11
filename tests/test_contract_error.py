"""The body of a failed answer of the memory server and how it is read."""

import json

import pytest

from agent_pfc.core.common.contract_codec import decode_value, encode_value
from agent_pfc.core.common.contract_error import (
    MAX_MESSAGE_CHARS,
    ErrorAnswer,
    failure_from_error_body,
)
from agent_pfc.core.common.contract_version import (
    CONTRACT_VERSION,
    ContractVersion,
)
from agent_pfc.core.common.failures import Failure, FailureKind


def _body(**changes: object) -> bytes:
    data: dict[str, object] = {
        "version": {"major": CONTRACT_VERSION.major, "minor": CONTRACT_VERSION.minor},
        "kind": "unknown_project",
        "message": "no such project",
    }
    data.update(changes)
    return json.dumps(data).encode()


def test_error_answer_rejects_a_bad_version_a_bad_kind_and_a_blank_message() -> None:
    good = {"version": CONTRACT_VERSION, "kind": FailureKind.BACKEND_FAILED}
    for bad in (
        {**good, "version": "1.0", "message": "x"},
        {**good, "kind": "backend_failed", "message": "x"},
        {**good, "message": "  "},
        {**good, "message": 3},
    ):
        with pytest.raises(Failure) as raised:
            ErrorAnswer(**bad)  # type: ignore[arg-type]
        assert raised.value.kind is FailureKind.INVALID_INPUT


def test_error_answer_encodes_and_decodes_through_the_contract_codec() -> None:
    answer = ErrorAnswer(
        version=CONTRACT_VERSION, kind=FailureKind.UNKNOWN_PROJECT, message="gone"
    )
    encoded = encode_value(answer)
    assert encoded == {
        "version": {"major": 1, "minor": 0},
        "kind": "unknown_project",
        "message": "gone",
    }
    assert decode_value(ErrorAnswer, encoded, "") == answer


def test_failure_from_error_body_gives_the_servers_kind_or_request_failed() -> None:
    kept = failure_from_error_body(404, _body())
    assert kept.kind is FailureKind.UNKNOWN_PROJECT
    assert kept.message == "no such project"
    bad = (b"", b"not json", b"[1]", b'{"a": 1}')
    assert failure_from_error_body(500, _body(message="  keep  ")).message == "  keep  "
    deep = b"[" * 100_000 + b"]" * 100_000
    assert "status 500" in failure_from_error_body(500, deep).message
    for body in (*bad, _body(kind="bogus"), _body(message=" ")):
        failed = failure_from_error_body(502, body)
        assert failed.kind is FailureKind.REQUEST_FAILED
        assert "502" in failed.message


def test_failure_from_error_body_flags_a_version_and_cuts_a_long_message() -> None:
    newer = _body(version={"major": CONTRACT_VERSION.major + 1, "minor": 0})
    wrong = FailureKind.INCOMPATIBLE_VERSION
    assert failure_from_error_body(400, newer).kind is wrong
    minor = _body(version={"major": 1, "minor": CONTRACT_VERSION.minor + 1})
    assert failure_from_error_body(400, minor).kind is wrong
    long = failure_from_error_body(500, _body(message="x" * 100_000))
    assert long.kind is FailureKind.UNKNOWN_PROJECT
    assert len(long.message) <= MAX_MESSAGE_CHARS + 3
    assert ContractVersion(major=1, minor=0) == CONTRACT_VERSION


@pytest.mark.parametrize("status", [0, 200, 10**30, None, True, "500", object()])
@pytest.mark.parametrize(
    "body",
    [
        None,
        b"",
        b"\xff\xfe",
        b"\x00",
        b"[" * 100_000,
        b'{"version": {"major": 10, "minor": 1e999}}',
        b'{"version": 1, "kind": 2, "message": "secret-text"}',
        "a string",
        _body(kind=3),
        _body(version="x"),
    ],
)
def test_failure_from_error_body_never_raises_and_never_repeats_an_invalid_body(
    status: object, body: object
) -> None:
    failed = failure_from_error_body(status, body)
    assert isinstance(failed, Failure)
    assert "secret-text" not in failed.message


def test_encode_value_gives_a_plain_str_for_an_enumeration() -> None:
    encoded = encode_value(FailureKind.UNKNOWN_PROJECT)
    assert type(encoded) is str
    assert encoded == "unknown_project"
