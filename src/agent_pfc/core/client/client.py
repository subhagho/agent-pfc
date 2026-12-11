"""The one way modules call the memory server.

A MemoryClient encodes a request of the contract, sends it through a Transport,
and returns the answer of that operation or raises a shared Failure. It keeps no
state between calls, and never returns a part of an answer.
"""

import json
import time
from collections.abc import Callable

from agent_pfc.core.client.recording import ActivityRecorder
from agent_pfc.core.client.retry import RetryPolicy
from agent_pfc.core.client.transport import (
    TimedOut,
    Transport,
    TransportAnswer,
    Unreachable,
)
from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.contract_error import failure_from_error_body
from agent_pfc.core.common.contract_query import (
    CheckpointRequest,
    CheckpointResponse,
    DuplicateCheckRequest,
    DuplicateCheckResponse,
    NamesRequest,
    NamesResponse,
    PhraseQueryRequest,
    PhraseQueryResponse,
)
from agent_pfc.core.common.contract_registry import (
    OverwriteRequest,
    OverwriteResponse,
    RegisterRequest,
    RegisterResponse,
    RemoveRequest,
    RemoveResponse,
    ResolveRequest,
    ResolveResponse,
)
from agent_pfc.core.common.contract_update import UpdateRequest, UpdateResponse
from agent_pfc.core.common.contract_wire import (
    OPERATION_PATHS,
    REQUEST,
    decode_message,
    encode_message,
    message_name,
)
from agent_pfc.core.common.failures import Failure, FailureKind

_OK = 200
_EVENT = "client.call"


class MemoryClient:
    """Calls the operations of the memory server contract."""

    def __init__(
        self,
        transport: Transport,
        activity: ActivityRecorder,
        retry: RetryPolicy | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._transport = transport
        self._activity = activity
        self._retry = retry if retry is not None else RetryPolicy()
        self._sleep = sleep

    def register(self, request: RegisterRequest) -> RegisterResponse:
        return self._answer(request, RegisterResponse)

    def remove(self, request: RemoveRequest) -> RemoveResponse:
        return self._answer(request, RemoveResponse)

    def overwrite(self, request: OverwriteRequest) -> OverwriteResponse:
        return self._answer(request, OverwriteResponse)

    def resolve(self, request: ResolveRequest) -> ResolveResponse:
        return self._answer(request, ResolveResponse)

    def query_phrases(self, request: PhraseQueryRequest) -> PhraseQueryResponse:
        return self._answer(request, PhraseQueryResponse)

    def names(self, request: NamesRequest) -> NamesResponse:
        return self._answer(request, NamesResponse)

    def duplicate_check(
        self, request: DuplicateCheckRequest
    ) -> DuplicateCheckResponse:
        return self._answer(request, DuplicateCheckResponse)

    def checkpoint(self, request: CheckpointRequest) -> CheckpointResponse:
        return self._answer(request, CheckpointResponse)

    def update(self, request: UpdateRequest) -> UpdateResponse:
        return self._answer(request, UpdateResponse)

    def call(self, request: object) -> object:
        """Send any request of the contract and return the answer of its operation.

        A failure of the call is one activity record, with the operation, the
        outcome and the duration, and never the request.
        """
        started = time.monotonic()
        operation = "unknown"
        # Kept here, not on the client: it is one call's count of tries.
        tries = [0]
        try:
            operation = _operation(request)
            body = json.dumps(encode_message(request)).encode("utf-8")
            answer = self._send(operation, body, tries)
            result = self._understand(operation, request, answer)
        except Failure as failure:
            self._record(operation, failure.kind.value, started, tries[0])
            raise
        except Exception:
            # Whatever else goes wrong is a failed call like any other.
            self._record(operation, FailureKind.REQUEST_FAILED.value, started, tries[0])
            raise Failure(
                FailureKind.REQUEST_FAILED,
                f"the request {operation} could not be completed",
            ) from None
        self._record(operation, "ok", started, tries[0])
        return result

    def _answer[R](self, request: object, kind: type[R]) -> R:
        answer = self.call(request)
        if not isinstance(answer, kind):
            raise Failure(FailureKind.REQUEST_FAILED, "the answer is of another kind")
        return answer

    def _send(
        self, operation: str, body: bytes, tries: list[int]
    ) -> TransportAnswer:
        path = OPERATION_PATHS[operation]
        while True:
            tries[0] += 1
            try:
                answer = self._transport.send(path, body)
                if not isinstance(answer, TransportAnswer):
                    raise Failure(FailureKind.REQUEST_FAILED, "no answer was given")
                return answer
            except Unreachable:
                if tries[0] >= self._retry.attempts:
                    raise Failure(
                        FailureKind.SERVER_UNREACHABLE,
                        f"the memory server could not be reached for {operation}",
                    ) from None
                self._sleep(self._retry.wait_after(tries[0]))
            except TimedOut:
                raise Failure(
                    FailureKind.REQUEST_FAILED,
                    f"the memory server did not answer {operation} in time",
                ) from None
            except Failure:
                raise
            except Exception:
                raise Failure(
                    FailureKind.REQUEST_FAILED,
                    f"the request {operation} could not be completed",
                ) from None

    def _understand(
        self, operation: str, request: object, answer: TransportAnswer
    ) -> object:
        if answer.status != _OK:
            raise failure_from_error_body(answer.status, answer.body)
        try:
            decoded = decode_message(
                f"{operation}.response", json.loads(answer.body)
            )
            if isinstance(decoded, PhraseQueryResponse) and isinstance(
                request, PhraseQueryRequest
            ):
                decoded.require_answer_to(request)
        except Failure as failure:
            if failure.kind is FailureKind.INCOMPATIBLE_VERSION:
                raise
            raise Failure(
                FailureKind.REQUEST_FAILED,
                f"the answer to {operation} is not of the defined form",
            ) from None
        except (ValueError, RecursionError):
            raise Failure(
                FailureKind.REQUEST_FAILED,
                f"the answer to {operation} is not of the defined form",
            ) from None
        return decoded

    def _record(self, operation: str, outcome: str, started: float, tries: int) -> None:
        milliseconds = round((time.monotonic() - started) * 1000)
        message = f"{operation} {outcome} in {milliseconds} ms"
        if tries > 1:
            message += f" after {tries} tries"
        level = ActivityLevel.INFO if outcome == "ok" else ActivityLevel.WARNING
        try:
            self._activity.record(level, _EVENT, message)
        except Exception:
            # A broken log never turns a good call into a failed one, nor hides
            # the failure of a bad one.
            pass


def _operation(request: object) -> str:
    name = message_name(request)
    operation, _, direction = name.partition(".")
    if direction != REQUEST:
        raise Failure(FailureKind.INVALID_INPUT, "the value is not a request")
    return operation
