"""The httpx transport, against a standard-library server on this machine."""

import json
import socket
import threading
import time
import tomllib
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from test_client import FakeRecorder, FakeSleep, failed, pairs

from agent_pfc.core.client.client import MemoryClient
from agent_pfc.core.client.httpx_transport import WORKER_NAME, HttpxTransport
from agent_pfc.core.client.transport import TimedOut, Unreachable
from agent_pfc.core.common.contract_version import CONTRACT_VERSION
from agent_pfc.core.common.contract_wire import OPERATION_PATHS, encode_message
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import ClientSettings, ServerSettings

ROOT = Path(__file__).parent.parent
LIMITS = ClientSettings(connect_timeout_seconds=1, request_timeout_seconds=0.5)
# For the timing tests, whose margins are wide enough for a busy machine.
SLOW_LIMITS = ClientSettings(connect_timeout_seconds=1, request_timeout_seconds=1.0)

Behaviour = Callable[[BaseHTTPRequestHandler, bytes], None]


def reply(handler: BaseHTTPRequestHandler, status: int, body: bytes) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def answering(status: int, body: bytes) -> Behaviour:
    def behaviour(handler: BaseHTTPRequestHandler, sent: bytes) -> None:
        reply(handler, status, body)

    return behaviour


@contextmanager
def serving(behaviour: Behaviour, port: int = 0) -> Iterator[ServerSettings]:
    """A server whose every POST is answered by `behaviour`; on a free port if 0."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            behaviour(self, body)

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    # A handler that is still waiting must not hold up the end of a test.
    server.block_on_close = False
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield ServerSettings(host="127.0.0.1", port=server.server_address[1])
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def memory(
    settings: ServerSettings,
    max_answer_bytes: int = 1_000_000,
    limits: ClientSettings = LIMITS,
) -> tuple[MemoryClient, FakeSleep]:
    sleep = FakeSleep()
    transport = HttpxTransport(settings, limits, max_answer_bytes)
    return MemoryClient(transport, FakeRecorder(), None, sleep), sleep


def test_pyproject_toml_and_uv_lock_both_name_httpx() -> None:
    # httpx was added with `uv add --system-certs httpx`, as the certificate check
    # of the machine it was built on requires; the lock holds what that resolved.
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert any(d.startswith("httpx") for d in project["project"]["dependencies"])
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    assert "httpx" in {package["name"] for package in lock["package"]}
    # The way it was added is written down where a person sets the project up.
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "uv add --system-certs httpx" in readme
    # And the output of that command is kept with the Story's records.
    record = next(ROOT.glob("docs/epics/*/S007/HTTPX.md")).read_text(encoding="utf-8")
    assert "$ uv add --system-certs" in record and "httpx" in record
    # And it is what the code imports.
    import httpx  # noqa: F401


def test_a_request_through_the_httpx_transport_returns_the_servers_answer() -> None:
    request, response = pairs()["register"]
    seen: list[tuple[str, bytes, str]] = []

    def compatible(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        seen.append((handler.path, body, handler.headers.get("Content-Type", "")))
        reply(handler, 200, json.dumps(encode_message(response)).encode())

    with serving(compatible) as settings:
        client, sleep = memory(settings)
        assert client.register(request) == response
        transport = HttpxTransport(settings, LIMITS)
        answer = transport.send(OPERATION_PATHS["register"], b"{}")
    assert (answer.status, json.loads(answer.body)["version"]) == (
        200,
        {"major": CONTRACT_VERSION.major, "minor": CONTRACT_VERSION.minor},
    )
    assert [path for path, _, _ in seen] == [OPERATION_PATHS["register"]] * 2
    assert json.loads(seen[0][1])["version"]["major"] == CONTRACT_VERSION.major
    assert seen[0][2] == "application/json"
    assert sleep.waits == []


def test_a_call_to_a_port_nobody_listens_on_raises_server_unreachable() -> None:
    request, _ = pairs()["register"]
    settings = ServerSettings(host="127.0.0.1", port=free_port())
    transport = HttpxTransport(settings, LIMITS)
    with pytest.raises(Unreachable):
        transport.send("/v1/register", b"{}")
    client, sleep = memory(settings)
    with pytest.raises(Failure) as caught:
        client.register(request)
    assert caught.value.kind is FailureKind.SERVER_UNREACHABLE
    assert sleep.waits == [0.2, 0.4, 0.8, 1.6]


@pytest.fixture
def call_ended(monkeypatch: pytest.MonkeyPatch) -> threading.Event:
    """Set when the thread of a call has ended its work."""
    ended = threading.Event()
    run = threading.Thread.run

    def tracked(thread: threading.Thread) -> None:
        try:
            run(thread)
        finally:
            if thread.name == WORKER_NAME:
                ended.set()

    monkeypatch.setattr(threading.Thread, "run", tracked)
    return ended


def test_an_answer_slower_than_the_request_limit_raises_request_failed(
    call_ended: threading.Event,
) -> None:
    request, response = pairs()["register"]
    release = threading.Event()

    def slow(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        release.wait(5)
        reply(handler, 200, json.dumps(encode_message(response)).encode())

    def trickle(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        # Each wait is short; only the whole request is too long.
        data = json.dumps(encode_message(response)).encode()
        handler.send_response(200)
        handler.send_header("Content-Length", str(len(data)))
        handler.end_headers()
        for byte in data:
            handler.wfile.write(bytes([byte]))
            handler.wfile.flush()
            release.wait(0.05)
            if release.is_set():
                return

    def late_headers(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        # The headers arrive a little at a time, each part within the read limit.
        handler.wfile.write(b"HTTP/1.1 200 OK\r\n")
        handler.wfile.flush()
        for _ in range(100):
            release.wait(0.2)
            if release.is_set():
                return
            handler.wfile.write(b"X-Slow: 1\r\n")
            handler.wfile.flush()

    def stalled(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        # Each wait is below the limit but together they pass it: the second wait
        # must be cut to what is left of the whole request.
        handler.send_response(200)
        handler.send_header("Content-Length", "10")
        handler.end_headers()
        release.wait(0.6)
        handler.wfile.write(b"x")
        handler.wfile.flush()
        release.wait(5)

    try:
        for behaviour in (slow, trickle, late_headers, stalled):
            with serving(behaviour) as settings:
                transport = HttpxTransport(settings, SLOW_LIMITS)
                call_ended.clear()
                started = time.monotonic()
                with pytest.raises(TimedOut):
                    transport.send("/v1/register", b"{}")
                # Held to the limit of 1 s, not to the limit plus a wait of 0.6 s.
                assert time.monotonic() - started < 1.4, behaviour
                # The connection is closed, so the thread of the call ends at once.
                assert call_ended.wait(2.0), behaviour
                if behaviour is not slow:
                    continue
                # Through the client, a time-out is request_failed and not retried.
                client, sleep = memory(settings, limits=SLOW_LIMITS)
                with pytest.raises(Failure) as caught:
                    client.register(request)
                assert caught.value.kind is FailureKind.REQUEST_FAILED
                assert sleep.waits == []
    finally:
        release.set()


def test_a_too_long_answer_and_a_broken_connection_are_request_failed() -> None:
    request, _ = pairs()["register"]

    def declared_long(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        reply(handler, 200, b"x" * 5000)

    def streamed_long(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        # No length is declared: the answer ends when the connection closes.
        handler.send_response(200)
        handler.end_headers()
        handler.wfile.write(b"x" * 5000)
        handler.close_connection = True

    def broken(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        handler.send_response(200)
        handler.send_header("Content-Length", "100")
        handler.end_headers()
        handler.wfile.write(b"x" * 10)
        handler.wfile.flush()
        handler.close_connection = True

    def reset(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        handler.connection.close()

    for behaviour in (declared_long, streamed_long, broken, reset):
        with serving(behaviour) as settings:
            client, sleep = memory(settings, max_answer_bytes=1000)
            with pytest.raises(Failure) as caught:
                client.register(request)
            assert caught.value.kind is FailureKind.REQUEST_FAILED, behaviour
            assert sleep.waits == [], behaviour
    # An answer at the limit is read whole.
    with serving(answering(200, b"x" * 1000)) as settings:
        answer = HttpxTransport(settings, LIMITS, 1000).send("/v1/register", b"{}")
        assert len(answer.body) == 1000


def test_an_incompatible_answer_and_a_failure_answer_give_the_shared_failure() -> None:
    request, response = pairs()["register"]
    newer = encode_message(response)
    newer["version"] = {"major": CONTRACT_VERSION.major + 1, "minor": 0}
    unknown = failed(404, FailureKind.UNKNOWN_PROJECT, "no such project")
    incompatible = failed(400, FailureKind.INCOMPATIBLE_VERSION)
    cases: list[tuple[int, bytes, FailureKind]] = [
        (200, json.dumps(newer).encode(), FailureKind.INCOMPATIBLE_VERSION),
        (unknown.status, unknown.body, FailureKind.UNKNOWN_PROJECT),
        (incompatible.status, incompatible.body, FailureKind.INCOMPATIBLE_VERSION),
        (500, b"<html>oops</html>", FailureKind.REQUEST_FAILED),
    ]
    for status, body, kind in cases:
        with serving(answering(status, body)) as server:
            client, _ = memory(server)
            with pytest.raises(Failure) as caught:
                client.register(request)
            assert caught.value.kind is kind
            assert "oops" not in caught.value.message


def test_the_transport_refuses_a_bad_answer_limit() -> None:
    build: Any = HttpxTransport
    for limit in (0, -1, True, 1.5):
        with pytest.raises(Failure) as caught:
            build(ServerSettings(), ClientSettings(), limit)
        assert caught.value.kind is FailureKind.INVALID_INPUT


def test_a_connection_refused_at_first_is_tried_again_against_a_real_server() -> None:
    request, response = pairs()["register"]
    port = free_port()
    stack = ExitStack()
    started: list[int] = []

    def start_server(seconds: float) -> None:
        # The first try found nobody; by the second one a server is listening.
        started.append(1)
        body = json.dumps(encode_message(response)).encode()
        stack.enter_context(serving(answering(200, body), port))

    with stack:
        transport = HttpxTransport(ServerSettings(host="127.0.0.1", port=port), LIMITS)
        client = MemoryClient(transport, FakeRecorder(), None, start_server)
        assert client.register(request) == response
    assert started == [1]


def test_the_transport_formats_an_ipv6_address_and_caps_the_connect_wait() -> None:
    transport = HttpxTransport(ServerSettings(host="::1", port=80), LIMITS)
    assert transport._base_url == "http://[::1]:80"
    assert HttpxTransport(ServerSettings(), LIMITS)._base_url == "http://127.0.0.1:7737"
    wide = ClientSettings(connect_timeout_seconds=100, request_timeout_seconds=1)
    assert HttpxTransport(ServerSettings(), wide)._timeout.connect == 1


def test_a_path_that_cannot_be_sent_and_a_redirect_are_request_failed() -> None:
    request, _ = pairs()["register"]
    transport = HttpxTransport(ServerSettings(), LIMITS)
    with pytest.raises(Failure) as caught:
        transport.send("/v1/\x00", b"{}")
    assert caught.value.kind is FailureKind.REQUEST_FAILED

    def redirect(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        handler.send_response(302)
        handler.send_header("Location", "http://127.0.0.1:1/elsewhere")
        handler.send_header("Content-Length", "0")
        handler.end_headers()

    with serving(redirect) as settings:
        # It is not followed: the answer is the 302, which is not an answer.
        answer = HttpxTransport(settings, LIMITS).send("/v1/register", b"{}")
        assert answer.status == 302
        client, sleep = memory(settings)
        with pytest.raises(Failure) as caught:
            client.register(request)
        assert caught.value.kind is FailureKind.REQUEST_FAILED
        assert "302" in caught.value.message
        assert sleep.waits == []


def test_a_connect_that_times_out_is_unreachable_and_tried_again() -> None:
    import httpx

    from agent_pfc.core.client.httpx_transport import _translated

    assert isinstance(_translated(httpx.ConnectTimeout("slow")), Unreachable)
    assert isinstance(_translated(httpx.ReadTimeout("slow")), TimedOut)
    request, _ = pairs()["register"]
    steps = [Unreachable("slow connect") for _ in range(5)]
    sleep = FakeSleep()
    from test_client import FakeTransport

    client = MemoryClient(FakeTransport(*steps), FakeRecorder(), None, sleep)
    with pytest.raises(Failure) as caught:
        client.register(request)
    assert caught.value.kind is FailureKind.SERVER_UNREACHABLE
    assert len(sleep.waits) == 4


def test_the_transport_asks_for_an_answer_that_is_not_compressed() -> None:
    request, response = pairs()["register"]
    seen: list[str] = []

    def compatible(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        seen.append(handler.headers.get("Accept-Encoding", ""))
        reply(handler, 200, json.dumps(encode_message(response)).encode())

    with serving(compatible) as settings:
        client, _ = memory(settings)
        assert client.register(request) == response
    assert seen == ["identity"]


def test_a_compressed_answer_is_refused_before_it_is_expanded() -> None:
    import gzip

    request, _ = pairs()["register"]
    bomb = gzip.compress(b"0" * 50_000_000)
    assert len(bomb) < 100_000

    def compressed(handler: BaseHTTPRequestHandler, body: bytes) -> None:
        handler.send_response(200)
        handler.send_header("Content-Encoding", "gzip")
        handler.send_header("Content-Length", str(len(bomb)))
        handler.end_headers()
        handler.wfile.write(bomb)

    with serving(compressed) as settings:
        client, sleep = memory(settings, max_answer_bytes=1_000_000)
        with pytest.raises(Failure) as caught:
            client.register(request)
    assert caught.value.kind is FailureKind.REQUEST_FAILED
    # Refused for being compressed, not for its length once expanded.
    assert "compressed" in caught.value.message
    assert sleep.waits == []
