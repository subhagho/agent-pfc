"""The Transport that reaches the memory server over HTTP, with httpx.

This is the only module of the client that imports httpx, so no other part of
it knows how a body reaches the server.
"""

import threading

import httpx

from agent_pfc.core.client.transport import TimedOut, TransportAnswer, Unreachable
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import ClientSettings, ServerSettings

DEFAULT_MAX_ANSWER_BYTES = 16 * 1024 * 1024
# The name of the thread of a call, which tests and a debugger can look for.
WORKER_NAME = "agent-pfc-client-call"


class HttpxTransport:
    """Sends each request as a POST of JSON to the server and reads the answer.

    A connection is made for each call, so nothing is kept from one call for the
    next. An answer longer than `max_answer_bytes` is not read further.
    """

    def __init__(
        self,
        server: ServerSettings,
        client: ClientSettings,
        max_answer_bytes: int = DEFAULT_MAX_ANSWER_BYTES,
    ) -> None:
        if (
            not isinstance(max_answer_bytes, int)
            or isinstance(max_answer_bytes, bool)
            or max_answer_bytes < 1
        ):
            raise Failure(
                FailureKind.INVALID_INPUT,
                "max_answer_bytes must be a whole number, one or more",
            )
        # An address with a colon is an IPv6 one, which a URL puts in brackets.
        host = f"[{server.host}]" if ":" in server.host else server.host
        self._base_url = f"http://{host}:{server.port}"
        self._request_seconds = client.request_timeout_seconds
        # The connection is part of the request, so it never waits longer than it.
        self._timeout = httpx.Timeout(
            client.request_timeout_seconds,
            connect=min(
                client.connect_timeout_seconds, client.request_timeout_seconds
            ),
        )
        self._max_answer_bytes = max_answer_bytes

    def send(self, path: str, body: bytes) -> TransportAnswer:
        """The status and whole body of the answer to a POST of `body`.

        The call runs in a thread of its own, so that the whole of it, from the
        connection to the last byte, can be held to the request limit whatever the
        server does. A call that passes it is given up: its connection is closed so
        that its thread ends at once, and the thread is a daemon in any case.
        """
        outcome: list[TransportAnswer | BaseException] = []
        given_up = threading.Event()
        # The proxies of the environment are not used: the server is on this machine.
        client = httpx.Client(
            base_url=self._base_url, timeout=self._timeout, trust_env=False
        )

        def work() -> None:
            try:
                outcome.append(self._post(client, path, body, given_up))
            except BaseException as error:
                outcome.append(error)
            finally:
                client.close()

        worker = threading.Thread(target=work, name=WORKER_NAME, daemon=True)
        worker.start()
        worker.join(self._request_seconds)
        if worker.is_alive():
            given_up.set()
            try:
                client.close()
            except Exception:
                # The thread ends by its own limits then.
                pass
            raise TimedOut("the whole request took too long")
        result = outcome[0]
        if isinstance(result, BaseException):
            raise _translated(result) from None
        return result

    def _post(
        self,
        client: httpx.Client,
        path: str,
        body: bytes,
        given_up: threading.Event,
    ) -> TransportAnswer:
        with client.stream(
            "POST",
            path,
            content=body,
            # Asked for uncompressed; an answer that is compressed is refused below.
            headers={
                "Content-Type": "application/json",
                "Accept-Encoding": "identity",
            },
        ) as response:
            declared = response.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > self._max_answer_bytes:
                raise _failed("the answer is longer than the limit")
            # A compressed answer could grow far past the limit in one chunk when
            # it is decoded, so one is not accepted, and the bytes are read raw.
            encoding = response.headers.get("content-encoding", "").strip().lower()
            if encoding not in ("", "identity"):
                raise _failed("the answer is compressed")
            received = bytearray()
            for chunk in response.iter_raw():
                received += chunk
                if len(received) > self._max_answer_bytes:
                    raise _failed("the answer is longer than the limit")
                if given_up.is_set():
                    raise TimedOut("the whole request took too long")
            return TransportAnswer(status=response.status_code, body=bytes(received))


def _translated(error: BaseException) -> BaseException:
    """What the client is told for an error of the call."""
    if isinstance(error, TimedOut | Unreachable | Failure):
        return error
    # Nothing was sent before a connection was made, so a connect that timed out
    # is as safe to try again as one that was refused.
    if isinstance(error, httpx.ConnectError | httpx.ConnectTimeout):
        return Unreachable("the server could not be reached")
    if isinstance(error, httpx.TimeoutException):
        return TimedOut("a time limit passed")
    if isinstance(error, httpx.HTTPError):
        return _failed("the connection broke")
    if isinstance(error, httpx.InvalidURL):
        return _failed("the path is not one that can be sent to")
    return _failed("the request could not be completed")


def _failed(message: str) -> Failure:
    return Failure(FailureKind.REQUEST_FAILED, message)
