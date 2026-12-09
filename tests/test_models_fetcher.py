"""The Hugging Face download, against a mocked host."""

from collections.abc import Callable, Iterator
from dataclasses import replace
from functools import partial
from pathlib import Path

import httpx
import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry
from agent_pfc.core.models.httpx_fetcher import HttpxFetcher

ENTRY = ManifestEntry(
    provider="huggingface",
    model="owner/model",
    file="sub/m.gguf",
    revision="370f27d7550e0def9b39c1f16d3fbaa13aa67728",
    sha256="0" * 64,
)
URL = f"https://huggingface.co/owner/model/resolve/{ENTRY.revision}/sub/m.gguf"

Handler = Callable[[httpx.Request], httpx.Response]
Serve = Callable[[Handler], list[httpx.Request]]


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> Serve:
    """Answers every request with `handler`; gives the list of those made."""

    def install(handler: Handler) -> list[httpx.Request]:
        requests: list[httpx.Request] = []

        def record(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return handler(request)

        transport = httpx.MockTransport(record)
        monkeypatch.setattr(httpx, "Client", partial(httpx.Client, transport=transport))
        return requests

    return install


def failure_of(destination: Path, entry: ManifestEntry = ENTRY) -> Failure:
    with pytest.raises(Failure) as raised:
        HttpxFetcher().fetch(entry, destination)
    return raised.value


def test_only_the_url_of_the_pinned_revision_is_requested_without_credentials(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(lambda request: httpx.Response(200, content=b"model"))
    HttpxFetcher().fetch(ENTRY, tmp_path / "part")
    assert [(r.method, str(r.url)) for r in requests] == [("GET", URL)]
    assert not {"authorization", "cookie", "proxy-authorization"} & set(
        requests[0].headers
    )
    assert (tmp_path / "part").read_bytes() == b"model"


def test_a_redirect_of_the_host_is_followed(serve: Serve, tmp_path: Path) -> None:
    # The host answers a large file with the address of a content server.
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.host == "huggingface.co":
            return httpx.Response(302, headers={"Location": "https://cdn.test/blob"})
        return httpx.Response(200, content=b"model")

    requests = serve(answer)
    HttpxFetcher().fetch(ENTRY, tmp_path / "part")
    assert [str(r.url) for r in requests] == [URL, "https://cdn.test/blob"]
    assert (tmp_path / "part").read_bytes() == b"model"


@pytest.mark.parametrize("location", ["https://cdn.test/blob", "/elsewhere"])
def test_a_redirect_carries_no_credentials(
    location: str, serve: Serve, tmp_path: Path
) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if str(request.url) == URL:
            return httpx.Response(
                302, headers={"Location": location, "Set-Cookie": "session=1"}
            )
        return httpx.Response(200, content=b"model")

    requests = serve(answer)
    HttpxFetcher().fetch(ENTRY, tmp_path / "part")
    assert len(requests) == 2
    for request in requests:
        assert not {"authorization", "cookie", "proxy-authorization"} & set(
            request.headers
        )


def test_a_redirect_that_is_not_https_is_refused_and_not_requested(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(
        lambda request: httpx.Response(
            302, headers={"Location": "http://cdn.test/secret"}
        )
    )
    failure = failure_of(tmp_path / "part")
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert "not HTTPS" in failure.message
    assert "secret" not in failure.message
    assert [str(r.url) for r in requests] == [URL]
    assert not (tmp_path / "part").exists()


def test_a_name_cannot_change_the_shape_of_the_url(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(lambda request: httpx.Response(200))
    entry = replace(ENTRY, file="a?b#c.gguf", revision="refs/pr/1")
    HttpxFetcher().fetch(entry, tmp_path / "part")
    assert requests[0].url.raw_path == (
        b"/owner/model/resolve/refs%2Fpr%2F1/a%3Fb%23c.gguf"
    )


def test_a_body_larger_than_one_chunk_is_streamed_to_the_destination(
    serve: Serve, tmp_path: Path
) -> None:
    chunk = 65_536
    destination = tmp_path / "part"
    written_before_the_end: list[int] = []

    class Body(httpx.SyncByteStream):
        def __iter__(self) -> Iterator[bytes]:
            yield b"a" * chunk
            yield b"b" * chunk
            written_before_the_end.append(destination.stat().st_size)
            yield b"c"

    serve(lambda request: httpx.Response(200, stream=Body()))
    HttpxFetcher(chunk_bytes=chunk).fetch(ENTRY, destination)
    assert written_before_the_end[0] >= chunk
    assert destination.read_bytes() == b"a" * chunk + b"b" * chunk + b"c"


@pytest.mark.parametrize(
    ("error", "said"),
    [
        (httpx.ConnectError, "connection"),
        (httpx.ReadTimeout, "in time"),
        (httpx.RemoteProtocolError, "connection"),
    ],
)
def test_a_connection_error_or_timeout_is_a_backend_failure(
    error: type[httpx.TransportError], said: str, serve: Serve, tmp_path: Path
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise error("secret detail", request=request)

    serve(fail)
    failure = failure_of(tmp_path / "part")
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert said in failure.message
    assert "secret" not in failure.message


def test_a_transfer_that_breaks_off_is_a_backend_failure(
    serve: Serve, tmp_path: Path
) -> None:
    class Broken(httpx.SyncByteStream):
        def __iter__(self) -> Iterator[bytes]:
            yield b"half"
            raise httpx.ReadError("secret detail")

    serve(lambda request: httpx.Response(200, stream=Broken()))
    failure = failure_of(tmp_path / "part")
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert "secret" not in failure.message


@pytest.mark.parametrize("status", [206, 302, 404, 500])
def test_an_error_status_is_a_backend_failure_naming_the_code(
    status: int, serve: Serve, tmp_path: Path
) -> None:
    serve(lambda request: httpx.Response(status, content=b"secret body"))
    failure = failure_of(tmp_path / "part")
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert failure.message == f"the host answered with status {status}"
    assert not (tmp_path / "part").exists()


@pytest.mark.parametrize("status", [401, 403])
def test_refused_access_is_a_backend_failure_saying_so(
    status: int, serve: Serve, tmp_path: Path
) -> None:
    serve(lambda request: httpx.Response(status))
    failure = failure_of(tmp_path / "part")
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert "access was refused" in failure.message


@pytest.mark.parametrize(
    ("variable", "value", "said"),
    [
        ("HTTPS_PROXY", "ftp://proxy.test", "proxy"),
        ("SSL_CERT_FILE", "/nonexistent/secret.pem", "certificate"),
    ],
)
def test_a_setting_of_the_environment_that_cannot_be_used_is_a_backend_failure(
    variable: str,
    value: str,
    said: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in ("ALL_PROXY", "HTTPS_PROXY", "HTTP_PROXY", "SSL_CERT_FILE"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)
    monkeypatch.setenv(variable, value)
    failure = failure_of(tmp_path / "part")
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert said in failure.message
    assert "secret" not in failure.message
    assert not (tmp_path / "part").exists()


def test_a_proxy_that_needs_a_missing_package_is_a_backend_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(**options: object) -> httpx.Client:
        raise ImportError("socksio is not installed: secret")

    monkeypatch.setattr(httpx, "Client", missing)
    failure = failure_of(tmp_path / "part")
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert "proxy" in failure.message
    assert "secret" not in failure.message


def test_another_provider_is_refused_with_no_request(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(lambda request: httpx.Response(200))
    failure = failure_of(tmp_path / "part", replace(ENTRY, provider="elsewhere"))
    assert failure.kind is FailureKind.INVALID_CONFIGURATION
    assert "elsewhere" in failure.message
    assert requests == []
