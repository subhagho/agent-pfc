"""The Transport that reaches the memory server over HTTP, with httpx.

This is the only module that imports httpx, so no other part of the client
knows how a body reaches the server.
"""

import time

import httpx

from agent_pfc.core.client.transport import TimedOut, TransportAnswer, Unreachable
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import ClientSettings, ServerSettings

DEFAULT_MAX_ANSWER_BYTES = 16 * 1024 * 1024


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
        self._timeout = httpx.Timeout(
            client.request_timeout_seconds, connect=client.connect_timeout_seconds
        )
        self._max_answer_bytes = max_answer_bytes

    def send(self, path: str, body: bytes) -> TransportAnswer:
        """The status and whole body of the answer to a POST of `body`."""
        try:
            return self._post(path, body)
        except httpx.TimeoutException:
            raise TimedOut("a time limit passed") from None
        except httpx.ConnectError:
            raise Unreachable("the server could not be reached") from None
        except httpx.HTTPError:
            raise _failed("the connection broke") from None
        except httpx.InvalidURL:
            raise _failed("the path is not one that can be sent to") from None

    def _post(self, path: str, body: bytes) -> TransportAnswer:
        # The limit of httpx is for each wait; this one is for the whole request.
        deadline = time.monotonic() + self._request_seconds
        # The environment's proxies are not used: the server is on this machine.
        with httpx.Client(
            base_url=self._base_url, timeout=self._timeout, trust_env=False
        ) as client:
            with client.stream(
                "POST",
                path,
                content=body,
                headers={"Content-Type": "application/json"},
            ) as response:
                declared = response.headers.get("content-length", "")
                if declared.isdigit() and int(declared) > self._max_answer_bytes:
                    raise _failed("the answer is longer than the limit")
                received = bytearray()
                chunks = response.iter_bytes()
                while True:
                    # Each wait for more is cut to the time that is left.
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimedOut("the whole request took too long")
                    _limit_next_read(response, remaining)
                    chunk = next(chunks, None)
                    if chunk is None:
                        break
                    received += chunk
                    if len(received) > self._max_answer_bytes:
                        raise _failed("the answer is longer than the limit")
                return TransportAnswer(
                    status=response.status_code, body=bytes(received)
                )


def _limit_next_read(response: httpx.Response, seconds: float) -> None:
    """Lowers the wait of the connection's next read to `seconds`, if it can."""
    stream = response.extensions.get("network_stream")
    sock = stream.get_extra_info("socket") if stream is not None else None
    if sock is not None:
        sock.settimeout(seconds)


def _failed(message: str) -> Failure:
    return Failure(FailureKind.REQUEST_FAILED, message)
