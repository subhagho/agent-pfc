"""The memory client, against a fake transport, a fake recorder and a fake sleep."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from test_contract_wire import query_messages, registry_messages, update_messages

from agent_pfc.core.client.client import MemoryClient
from agent_pfc.core.client.retry import RetryPolicy
from agent_pfc.core.client.transport import TimedOut, TransportAnswer, Unreachable
from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.contract_codec import encode_value
from agent_pfc.core.common.contract_error import ErrorAnswer
from agent_pfc.core.common.contract_query import (
    PhraseQueryRequest,
    PhraseQueryResponse,
    PhraseResults,
)
from agent_pfc.core.common.contract_version import CONTRACT_VERSION
from agent_pfc.core.common.contract_wire import (
    OPERATION_PATHS,
    decode_message,
    encode_message,
    message_name,
)
from agent_pfc.core.common.failures import Failure, FailureKind

Step = TransportAnswer | Exception
METHODS = {
    "register": "register",
    "remove": "remove",
    "overwrite": "overwrite",
    "resolve": "resolve",
    "query": "query_phrases",
    "names": "names",
    "duplicate_check": "duplicate_check",
    "checkpoint": "checkpoint",
    "update": "update",
}


class FakeTransport:
    """Answers each send with the next step: an answer, or an error to raise."""

    def __init__(self, *steps: Step) -> None:
        self.steps = list(steps)
        self.sent: list[tuple[str, bytes]] = []

    def send(self, path: str, body: bytes) -> TransportAnswer:
        self.sent.append((path, body))
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


class FakeRecorder:
    def __init__(self, error: Exception | None = None) -> None:
        self.records: list[tuple[ActivityLevel, str, str]] = []
        self.error = error

    def record(self, level: ActivityLevel, event: str, message: str) -> None:
        if self.error is not None:
            raise self.error
        self.records.append((level, event, message))


class FakeSleep:
    def __init__(self) -> None:
        self.waits: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


def ok(message: object) -> TransportAnswer:
    body = json.dumps(encode_message(message)).encode()
    return TransportAnswer(status=200, body=body)


def failed(status: int, kind: FailureKind, message: str = "no") -> TransportAnswer:
    answer = ErrorAnswer(version=CONTRACT_VERSION, kind=kind, message=message)
    body = json.dumps(encode_value(answer)).encode()
    return TransportAnswer(status=status, body=body)


def pairs() -> dict[str, tuple[Any, Any]]:
    """The first request and the first answer of each operation."""
    messages = [*registry_messages(), *query_messages(), *update_messages()]
    found: dict[str, tuple[Any, Any]] = {}
    for operation in METHODS:
        request = next(m for m in messages if message_name(m) == f"{operation}.request")
        response = next(
            m for m in messages if message_name(m) == f"{operation}.response"
        )
        if isinstance(request, PhraseQueryRequest):
            response = PhraseQueryResponse(
                version=CONTRACT_VERSION,
                results=tuple(PhraseResults() for _ in request.phrases),
            )
        found[operation] = (request, response)
    return found


def client(
    transport: FakeTransport,
    recorder: FakeRecorder | None = None,
    sleep: FakeSleep | None = None,
    retry: RetryPolicy | None = None,
) -> MemoryClient:
    return MemoryClient(
        transport,
        recorder if recorder is not None else FakeRecorder(),
        retry,
        sleep if sleep is not None else FakeSleep(),
    )


def raised(call: Callable[[], object]) -> Failure:
    with pytest.raises(Failure) as caught:
        call()
    return caught.value


def query_pair() -> tuple[PhraseQueryRequest, PhraseQueryResponse]:
    request, response = pairs()["query"]
    assert isinstance(request, PhraseQueryRequest)
    assert isinstance(response, PhraseQueryResponse)
    return request, response


@pytest.mark.parametrize("operation", list(METHODS))
def test_every_operation_sends_its_request_to_its_path_and_returns_its_answer(
    operation: str,
) -> None:
    request, response = pairs()[operation]
    transport = FakeTransport(ok(response))
    method = getattr(client(transport), METHODS[operation])
    assert method(request) == response
    [(path, body)] = transport.sent
    assert path == OPERATION_PATHS[operation]
    assert decode_message(f"{operation}.request", json.loads(body)) == request
    # The generic call gives the same answer.
    again = FakeTransport(ok(response))
    assert client(again).call(request) == response


def test_a_refused_connection_is_tried_again_and_then_raises_server_unreachable() -> (
    None
):
    request, response = pairs()["register"]
    sleep = FakeSleep()
    transport = FakeTransport(Unreachable(), Unreachable(), ok(response))
    assert client(transport, sleep=sleep).register(request) == response
    assert (len(transport.sent), sleep.waits) == (3, [0.2, 0.4])

    once = FakeTransport(Unreachable())
    sleep = FakeSleep()
    policy = RetryPolicy(attempts=1)
    refused = raised(lambda: client(once, sleep=sleep, retry=policy).register(request))
    assert refused.kind is FailureKind.SERVER_UNREACHABLE
    assert (len(once.sent), sleep.waits) == (1, [])


@pytest.mark.parametrize(
    ("policy", "waits"),
    [
        (None, [0.2, 0.4, 0.8, 1.6]),
        (RetryPolicy(attempts=5, wait_seconds=3), [3, 6, 10, 10]),
        (RetryPolicy(attempts=3, wait_seconds=0), [0, 0]),
    ],
)
def test_waits_double_up_to_the_cap_and_the_call_fails_after_the_last_attempt(
    policy: RetryPolicy | None, waits: list[float]
) -> None:
    request, _ = pairs()["register"]
    sleep = FakeSleep()
    transport = FakeTransport(*[Unreachable() for _ in range(len(waits) + 1)])
    failure = raised(
        lambda: client(transport, sleep=sleep, retry=policy).register(request)
    )
    assert failure.kind is FailureKind.SERVER_UNREACHABLE
    assert (len(transport.sent), sleep.waits) == (len(waits) + 1, waits)


def test_a_time_out_is_not_retried_and_raises_request_failed() -> None:
    request, _ = pairs()["register"]
    sleep = FakeSleep()
    transport = FakeTransport(TimedOut(), Unreachable())
    failure = raised(lambda: client(transport, sleep=sleep).register(request))
    assert failure.kind is FailureKind.REQUEST_FAILED
    assert (len(transport.sent), sleep.waits) == (1, [])
    # A time-out after a refused connection is not retried either.
    transport = FakeTransport(Unreachable(), TimedOut(), Unreachable())
    failure = raised(lambda: client(transport).register(request))
    assert failure.kind is FailureKind.REQUEST_FAILED
    assert len(transport.sent) == 2


def test_a_failure_answer_and_an_incompatible_version_raise_the_shared_failure() -> (
    None
):
    request, response = pairs()["register"]
    named = failed(404, FailureKind.UNKNOWN_PROJECT, "no such project")
    failure = raised(lambda: client(FakeTransport(named)).register(request))
    assert (failure.kind, failure.message) == (
        FailureKind.UNKNOWN_PROJECT,
        "no such project",
    )

    for body in (b"", b"<html>", b'{"a": 1}'):
        answer = TransportAnswer(status=502, body=body)
        failure = raised(lambda: client(FakeTransport(answer)).register(request))
        assert failure.kind is FailureKind.REQUEST_FAILED
        assert "502" in failure.message

    incompatible = failed(400, FailureKind.INCOMPATIBLE_VERSION)
    failure = raised(lambda: client(FakeTransport(incompatible)).register(request))
    assert failure.kind is FailureKind.INCOMPATIBLE_VERSION

    data = encode_message(response)
    data["version"] = {"major": CONTRACT_VERSION.major + 1, "minor": 0}
    newer = TransportAnswer(status=200, body=json.dumps(data).encode())
    failure = raised(lambda: client(FakeTransport(newer)).register(request))
    assert failure.kind is FailureKind.INCOMPATIBLE_VERSION


def test_an_answer_not_of_the_defined_form_raises_request_failed() -> None:
    request, response = pairs()["register"]
    good = encode_message(response)
    bad_field = {**good, "outcome": "bogus"}
    extra = {**good, "extra": 1}
    bodies = [
        b"",
        b"not json",
        b"[]",
        b"{}",
        b"[" * 100_000,
        json.dumps(bad_field).encode(),
        json.dumps(extra).encode(),
    ]
    for body in bodies:
        answer = TransportAnswer(status=200, body=body)
        failure = raised(lambda: client(FakeTransport(answer)).register(request))
        assert failure.kind is FailureKind.REQUEST_FAILED, body[:20]

    query, answer_to_query = query_pair()
    results = answer_to_query.results
    wrong = PhraseQueryResponse(version=CONTRACT_VERSION, results=(*results, *results))
    failure = raised(lambda: client(FakeTransport(ok(wrong))).query_phrases(query))
    assert failure.kind is FailureKind.REQUEST_FAILED

    # An answer of another operation is not of the form either.
    other = pairs()["resolve"][1]
    failure = raised(lambda: client(FakeTransport(ok(other))).register(request))
    assert failure.kind is FailureKind.REQUEST_FAILED


def test_every_call_writes_one_activity_record_and_never_the_request_text() -> None:
    query, answer = query_pair()
    recorder = FakeRecorder()
    transport = FakeTransport(ok(answer), Unreachable(), ok(answer))
    memory = client(transport, recorder)
    memory.query_phrases(query)
    memory.query_phrases(query)
    [(first_level, event, first), (second_level, _, second)] = recorder.records
    assert (first_level, event) == (ActivityLevel.INFO, "client.call")
    assert first.startswith("query ok in ") and first.endswith(" ms")
    assert "tries" not in first
    assert second_level is ActivityLevel.INFO
    assert second.endswith("after 2 tries")

    failing = FakeRecorder()
    unknown = failed(404, FailureKind.UNKNOWN_PROJECT, "the secret message")
    raised(lambda: client(FakeTransport(unknown), failing).query_phrases(query))
    [(level, _, message)] = failing.records
    assert level is ActivityLevel.WARNING
    assert message.startswith("query unknown_project in ")

    # Neither the words of the request nor of the server's message are recorded.
    for text in (phrase.text for phrase in query.phrases):
        recorded = [record[2] for record in recorder.records + failing.records]
        assert all(text not in message for message in recorded)
    assert all("secret" not in record[2] for record in failing.records)

    unreachable = FakeRecorder()
    raised(
        lambda: client(
            FakeTransport(*[Unreachable()] * 5), unreachable
        ).query_phrases(query)
    )
    assert unreachable.records[0][2].endswith("after 5 tries")
    assert len(unreachable.records) == 1


@pytest.mark.parametrize(
    "error",
    [RuntimeError("log disk gone"), Failure(FailureKind.INVALID_INPUT, "event")],
)
def test_a_recorder_that_raises_does_not_change_the_result_of_the_call(
    error: Exception,
) -> None:
    request, response = pairs()["register"]
    recorder = FakeRecorder(error)
    assert client(FakeTransport(ok(response)), recorder).register(request) == response
    unknown = failed(404, FailureKind.UNKNOWN_PROJECT, "no such project")
    failure = raised(
        lambda: client(FakeTransport(unknown), recorder).register(request)
    )
    assert (failure.kind, failure.message) == (
        FailureKind.UNKNOWN_PROJECT,
        "no such project",
    )


def test_a_call_after_a_failed_call_works() -> None:
    request, response = pairs()["register"]
    transport = FakeTransport(
        *[Unreachable()] * 5,
        TimedOut(),
        TransportAnswer(status=500, body=b""),
        ok(response),
    )
    memory = client(transport)
    for kind in (
        FailureKind.SERVER_UNREACHABLE,
        FailureKind.REQUEST_FAILED,
        FailureKind.REQUEST_FAILED,
    ):
        assert raised(lambda: memory.register(request)).kind is kind
    assert memory.register(request) == response


def test_an_unexpected_error_in_a_call_is_a_failed_call_with_a_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import agent_pfc.core.client.client as module

    def broken(message: object) -> object:
        raise RecursionError("too deep")

    monkeypatch.setattr(module, "encode_message", broken)
    request, _ = pairs()["register"]
    recorder = FakeRecorder()
    memory = MemoryClient(FakeTransport(), recorder, None, FakeSleep())
    with pytest.raises(Failure) as caught:
        memory.register(request)
    assert caught.value.kind is FailureKind.REQUEST_FAILED
    assert len(recorder.records) == 1
