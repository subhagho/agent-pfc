"""The Hugging Face download, against a mocked host."""

import gzip
import inspect
import re
import socket
from collections.abc import Callable, Iterator
from dataclasses import replace
from functools import partial
from pathlib import Path

import httpx
import pytest
from https_host import Asked, Certificate, Reply, https_host, make_certificate

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry, ModelFetcher
from agent_pfc.core.models import httpx_fetcher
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


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """No real wait between attempts; gives the waits asked for."""
    asked: list[float] = []
    monkeypatch.setattr(httpx_fetcher.time, "sleep", asked.append)
    return asked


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
    entry = replace(ENTRY, file="a?b#c.gguf")
    HttpxFetcher().fetch(entry, tmp_path / "part")
    assert requests[0].url.raw_path == (
        f"/owner/model/resolve/{ENTRY.revision}/a%3Fb%23c.gguf".encode()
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


@pytest.mark.parametrize("status", [302, 404, 416, 500])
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


PAYLOAD = b"0123456789"


def ranges(requests: list[httpx.Request]) -> list[str]:
    return [r.headers["range"] for r in requests]


def host_with_ranges(
    payload: bytes = PAYLOAD,
    before: Callable[[int, int], httpx.Response | None] | None = None,
) -> Handler:
    """A host that answers a Range request as HTTP says; `before` may answer first."""

    def answer(request: httpx.Request) -> httpx.Response:
        found = re.fullmatch(r"bytes=(\d+)-(\d+)", request.headers["range"])
        assert found is not None
        first, last = int(found.group(1)), int(found.group(2))
        if before is not None and (early := before(first, last)) is not None:
            return early
        last = min(last, len(payload) - 1)
        return httpx.Response(
            206,
            content=payload[first : last + 1],
            headers={"Content-Range": f"bytes {first}-{last}/{len(payload)}"},
        )

    return answer


def test_a_file_is_asked_for_in_ranges_and_written_whole(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(host_with_ranges())
    HttpxFetcher(range_bytes=4).fetch(ENTRY, tmp_path / "part")
    assert ranges(requests) == ["bytes=0-3", "bytes=4-7", "bytes=8-9"]
    assert (tmp_path / "part").read_bytes() == PAYLOAD
    for request in requests:
        assert request.headers["accept-encoding"] == "identity"
        assert not {"authorization", "cookie"} & set(request.headers)


def test_a_file_of_a_whole_number_of_ranges_is_not_asked_for_again(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(host_with_ranges(b"01234567"))
    HttpxFetcher(range_bytes=4).fetch(ENTRY, tmp_path / "part")
    assert ranges(requests) == ["bytes=0-3", "bytes=4-7"]
    assert (tmp_path / "part").read_bytes() == b"01234567"


def test_a_file_smaller_than_a_range_is_one_request(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(host_with_ranges())
    HttpxFetcher(range_bytes=64).fetch(ENTRY, tmp_path / "part")
    assert ranges(requests) == ["bytes=0-63"]
    assert (tmp_path / "part").read_bytes() == PAYLOAD


def test_a_host_that_ignores_ranges_gives_the_whole_file_once(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(lambda request: httpx.Response(200, content=PAYLOAD))
    HttpxFetcher(range_bytes=4).fetch(ENTRY, tmp_path / "part")
    assert len(requests) == 1
    assert (tmp_path / "part").read_bytes() == PAYLOAD


def test_a_range_that_times_out_is_asked_for_again_and_the_file_is_whole(
    serve: Serve, tmp_path: Path, waits: list[float]
) -> None:
    failed: list[int] = []

    def flaky(first: int, last: int) -> httpx.Response | None:
        if first == 4 and not failed:
            failed.append(first)
            raise httpx.ReadTimeout("secret detail")
        return None

    requests = serve(host_with_ranges(before=flaky))
    HttpxFetcher(range_bytes=4, retry_wait=1.5).fetch(ENTRY, tmp_path / "part")
    assert ranges(requests) == ["bytes=0-3", "bytes=4-7", "bytes=4-7", "bytes=8-9"]
    assert (tmp_path / "part").read_bytes() == PAYLOAD
    assert waits == [1.5]


def test_a_range_that_breaks_off_is_asked_for_again_from_the_last_byte(
    serve: Serve, tmp_path: Path
) -> None:
    broken: list[int] = []

    class Breaks(httpx.SyncByteStream):
        def __iter__(self) -> Iterator[bytes]:
            yield PAYLOAD[4:6]
            raise httpx.ReadError("secret detail")

    def answer(first: int, last: int) -> httpx.Response | None:
        if first == 4 and not broken:
            broken.append(first)
            return httpx.Response(
                206, stream=Breaks(), headers={"Content-Range": "bytes 4-7/10"}
            )
        return None

    requests = serve(host_with_ranges(before=answer))
    # Bytes are written a chunk at a time, so a chunk of two is written at once.
    HttpxFetcher(range_bytes=4, chunk_bytes=2).fetch(ENTRY, tmp_path / "part")
    assert ranges(requests) == ["bytes=0-3", "bytes=4-7", "bytes=6-9"]
    assert (tmp_path / "part").read_bytes() == PAYLOAD


def test_a_range_that_ends_early_without_an_error_is_asked_for_again(
    serve: Serve, tmp_path: Path
) -> None:
    short: list[int] = []

    def answer(first: int, last: int) -> httpx.Response | None:
        if first == 0 and not short:
            short.append(first)
            return httpx.Response(
                206, content=b"01", headers={"Content-Range": "bytes 0-3/10"}
            )
        return None

    requests = serve(host_with_ranges(before=answer))
    HttpxFetcher(range_bytes=4).fetch(ENTRY, tmp_path / "part")
    assert ranges(requests) == ["bytes=0-3", "bytes=2-5", "bytes=6-9"]
    assert (tmp_path / "part").read_bytes() == PAYLOAD


def test_the_attempts_are_bounded_and_the_failure_says_nothing_of_the_cause(
    serve: Serve, tmp_path: Path, waits: list[float]
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("secret detail", request=request)

    requests = serve(fail)
    with pytest.raises(Failure) as raised:
        HttpxFetcher(retries=2, retry_wait=0.5).fetch(ENTRY, tmp_path / "part")
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert "in time" in raised.value.message
    assert "secret" not in raised.value.message
    assert len(requests) == 3
    assert waits == [0.5, 0.5]


def test_the_attempts_are_counted_for_each_range(
    serve: Serve, tmp_path: Path
) -> None:
    seen: set[int] = set()

    def once_each(first: int, last: int) -> httpx.Response | None:
        if first not in seen:
            seen.add(first)
            raise httpx.ReadTimeout("secret detail")
        return None

    requests = serve(host_with_ranges(before=once_each))
    # One new attempt is the most that is allowed for a range, and each range
    # needs one, so a count kept for the whole file would give up at the second.
    HttpxFetcher(range_bytes=4, retries=1).fetch(ENTRY, tmp_path / "part")
    assert (tmp_path / "part").read_bytes() == PAYLOAD
    assert len(requests) == 6


def test_an_attempt_that_wrote_bytes_still_counts_against_its_range(
    serve: Serve, tmp_path: Path
) -> None:
    class OneByteThenBreaks(httpx.SyncByteStream):
        def __iter__(self) -> Iterator[bytes]:
            yield b"x"
            raise httpx.ReadError("secret detail")

    def answer(request: httpx.Request) -> httpx.Response:
        first = int(request.headers["range"].split("=")[1].split("-")[0])
        return httpx.Response(
            206,
            stream=OneByteThenBreaks(),
            headers={"Content-Range": f"bytes {first}-{first + 3}/10"},
        )

    requests = serve(answer)
    with pytest.raises(Failure) as raised:
        HttpxFetcher(range_bytes=4, chunk_bytes=1, retries=2).fetch(
            ENTRY, tmp_path / "part"
        )
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert "secret" not in raised.value.message
    # One byte more each time, and still only the first try and two more.
    assert ranges(requests) == ["bytes=0-3", "bytes=1-4", "bytes=2-5"]


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Content-Range": "bytes 0-3/*"},
        {"Content-Range": "bytes 4-7/10"},
        # Starts later than asked: these bytes would be written in the wrong place.
        {"Content-Range": "bytes 1-3/10"},
        {"Content-Range": "bytes 0-7/10"},
        {"Content-Range": "bytes 0-3/3"},
        {"Content-Range": "bytes 3-0/10"},
        {"Content-Range": "items 0-3/10"},
    ],
)
def test_a_range_other_than_the_one_asked_for_is_a_backend_failure(
    headers: dict[str, str], serve: Serve, tmp_path: Path
) -> None:
    requests = serve(
        lambda request: httpx.Response(206, content=b"0123", headers=headers)
    )
    failure = failure_of_ranges(tmp_path / "part")
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert "range" in failure.message
    assert len(requests) == 1


def failure_of_ranges(destination: Path) -> Failure:
    with pytest.raises(Failure) as raised:
        HttpxFetcher(range_bytes=4).fetch(ENTRY, destination)
    return raised.value


def test_a_file_whose_size_changes_between_ranges_is_a_backend_failure(
    serve: Serve, tmp_path: Path
) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.headers["range"] == "bytes=0-3":
            return httpx.Response(
                206, content=b"0123", headers={"Content-Range": "bytes 0-3/10"}
            )
        return httpx.Response(
            206, content=b"4567", headers={"Content-Range": "bytes 4-7/12"}
        )

    serve(answer)
    failure = failure_of_ranges(tmp_path / "part")
    assert "changed" in failure.message


def test_the_size_stated_by_an_answer_that_ended_early_still_holds(
    serve: Serve, tmp_path: Path
) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.headers["range"] == "bytes=0-3":
            # Ends after two bytes of the four it declared, of a file of 10.
            return httpx.Response(
                206, content=b"01", headers={"Content-Range": "bytes 0-3/10"}
            )
        # The asked-for range is now answered as if the file had 6 bytes.
        return httpx.Response(
            206, content=b"2345", headers={"Content-Range": "bytes 2-5/6"}
        )

    serve(answer)
    failure = failure_of_ranges(tmp_path / "part")
    assert "changed" in failure.message


def test_more_bytes_than_the_range_stated_is_a_backend_failure(
    serve: Serve, tmp_path: Path
) -> None:
    serve(
        lambda request: httpx.Response(
            206, content=b"01234", headers={"Content-Range": "bytes 0-3/10"}
        )
    )
    failure = failure_of_ranges(tmp_path / "part")
    assert "more than" in failure.message


def test_a_host_that_ignores_a_later_range_starts_the_file_again(
    serve: Serve, tmp_path: Path
) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.headers["range"] == "bytes=0-3":
            return httpx.Response(
                206, content=b"0123", headers={"Content-Range": "bytes 0-3/10"}
            )
        return httpx.Response(200, content=PAYLOAD)

    requests = serve(answer)
    HttpxFetcher(range_bytes=4).fetch(ENTRY, tmp_path / "part")
    assert len(requests) == 2
    # Not the first four bytes twice: the whole file, once.
    assert (tmp_path / "part").read_bytes() == PAYLOAD


def test_a_status_that_is_no_answer_to_a_range_is_not_asked_for_again(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(lambda request: httpx.Response(404))
    failure = failure_of_ranges(tmp_path / "part")
    assert failure.message == "the host answered with status 404"
    assert len(requests) == 1


@pytest.mark.parametrize("status", [429, 500, 503, 599])
def test_a_range_answered_busy_is_asked_for_again_and_fails_after_the_retries(
    status: int, serve: Serve, tmp_path: Path, waits: list[float]
) -> None:
    requests = serve(
        lambda request: httpx.Response(status, headers={"Retry-After": "3"})
    )
    with pytest.raises(Failure) as raised:
        HttpxFetcher(range_bytes=4, retries=2).fetch(ENTRY, tmp_path / "part")
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.message == f"the host answered with status {status}"
    assert ranges(requests) == ["bytes=0-3"] * 3
    assert waits == [3.0, 3.0]
    assert not (tmp_path / "part").exists()


def test_a_range_turned_away_once_is_asked_for_again_and_the_file_is_whole(
    serve: Serve, tmp_path: Path
) -> None:
    turned_away: set[int] = set()

    def busy_once_each(first: int, last: int) -> httpx.Response | None:
        if first not in turned_away:
            turned_away.add(first)
            return httpx.Response(429 if first else 503)
        return None

    requests = serve(host_with_ranges(before=busy_once_each))
    # One new attempt is all that is allowed for a range, so each starts afresh.
    HttpxFetcher(range_bytes=4, retries=1).fetch(ENTRY, tmp_path / "part")
    assert (tmp_path / "part").read_bytes() == PAYLOAD
    assert len(requests) == 6


@pytest.mark.parametrize(
    ("stated", "waited"),
    [
        ("7", 7.0),
        ("0", 0.0),
        ("60", 60.0),
        ("120", 60.0),
        ("9" * 400, 60.0),
        (None, 1.5),
        ("", 1.5),
        ("-5", 1.5),
        ("2.5", 1.5),
        ("soon", 1.5),
        ("Wed, 21 Oct 2026 07:28:00 GMT", 1.5),
    ],
)
def test_the_retry_after_of_a_busy_host_is_waited_in_whole_seconds_up_to_a_cap(
    stated: str | None,
    waited: float,
    serve: Serve,
    tmp_path: Path,
    waits: list[float],
) -> None:
    headers = {} if stated is None else {"Retry-After": stated}
    serve(lambda request: httpx.Response(503, headers=headers))
    with pytest.raises(Failure):
        HttpxFetcher(retries=1, retry_wait=1.5).fetch(ENTRY, tmp_path / "part")
    assert waits == [waited]


def test_the_cap_on_a_retry_after_can_be_set(
    serve: Serve, tmp_path: Path, waits: list[float]
) -> None:
    serve(lambda request: httpx.Response(429, headers={"Retry-After": "30"}))
    with pytest.raises(Failure):
        HttpxFetcher(retries=1, max_retry_after=5.0).fetch(ENTRY, tmp_path / "part")
    assert waits == [5.0]


@pytest.mark.parametrize(
    "options",
    [
        {"range_bytes": 0},
        {"chunk_bytes": 0},
        {"retries": -1},
        {"retry_wait": -1.0},
        {"max_retry_after": -1.0},
    ],
)
def test_a_size_or_a_count_that_cannot_be_used_is_refused(
    options: dict[str, float],
) -> None:
    with pytest.raises(Failure) as raised:
        HttpxFetcher(**options)  # type: ignore[arg-type]
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION


def test_the_model_fetcher_contract_states_the_continue_rule() -> None:
    contract = " ".join((ModelFetcher.__doc__ or "").split())
    assert "continues after the bytes it finds at the destination" in contract
    assert "starts again from zero when it cannot" in contract
    assert "A fetch that fails leaves what it wrote" in contract
    parameters = inspect.signature(ModelFetcher.fetch).parameters
    assert list(parameters) == ["self", "entry", "destination"]


def test_a_destination_that_holds_the_start_of_the_file_is_continued(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(host_with_ranges())
    destination = tmp_path / "part"
    # Not the first bytes of the payload, to show that they are kept as found.
    destination.write_bytes(b"abc")
    HttpxFetcher(range_bytes=4).fetch(ENTRY, destination)
    assert ranges(requests) == ["bytes=3-6", "bytes=7-9"]
    assert destination.read_bytes() == b"abc" + PAYLOAD[3:]


def test_an_empty_destination_is_taken_from_the_first_byte(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(host_with_ranges())
    destination = tmp_path / "part"
    destination.write_bytes(b"")
    HttpxFetcher(range_bytes=64).fetch(ENTRY, destination)
    assert ranges(requests) == ["bytes=0-63"]
    assert destination.read_bytes() == PAYLOAD


def past_the_end(first: int, last: int) -> httpx.Response | None:
    if first >= len(PAYLOAD):
        return httpx.Response(416)
    return None


@pytest.mark.parametrize("held", [PAYLOAD, b"x" * 12], ids=["whole", "longer"])
def test_a_range_past_the_end_of_the_file_starts_it_again(
    held: bytes, serve: Serve, tmp_path: Path
) -> None:
    requests = serve(host_with_ranges(before=past_the_end))
    destination = tmp_path / "part"
    destination.write_bytes(held)
    HttpxFetcher(range_bytes=64).fetch(ENTRY, destination)
    assert ranges(requests) == [f"bytes={len(held)}-{len(held) + 63}", "bytes=0-63"]
    assert destination.read_bytes() == PAYLOAD


def test_the_bytes_a_416_refuses_are_dropped_at_once(
    serve: Serve, tmp_path: Path
) -> None:
    serve(
        lambda request: httpx.Response(
            416 if request.headers["range"].startswith("bytes=3-") else 404
        )
    )
    destination = tmp_path / "part"
    destination.write_bytes(b"abc")
    assert failure_of(destination).message == "the host answered with status 404"
    assert destination.read_bytes() == b""


def test_a_host_that_always_answers_416_is_asked_twice_and_no_more(
    serve: Serve, tmp_path: Path
) -> None:
    requests = serve(lambda request: httpx.Response(416))
    destination = tmp_path / "part"
    destination.write_bytes(b"abc")
    assert failure_of(destination).message == "the host answered with status 416"
    assert len(requests) == 2


def test_a_host_that_ignores_the_continuing_range_gives_the_file_from_the_start(
    serve: Serve, tmp_path: Path
) -> None:
    serve(lambda request: httpx.Response(200, content=PAYLOAD))
    destination = tmp_path / "part"
    destination.write_bytes(b"a longer text than the payload")
    HttpxFetcher().fetch(ENTRY, destination)
    assert destination.read_bytes() == PAYLOAD


def test_what_a_failed_fetch_wrote_is_continued_by_the_next(
    serve: Serve, tmp_path: Path
) -> None:
    gone: list[bool] = [True]

    def fails_at_the_second_range(first: int, last: int) -> httpx.Response | None:
        if first == 4 and gone:
            gone.pop()
            return httpx.Response(404)
        return None

    requests = serve(host_with_ranges(before=fails_at_the_second_range))
    destination = tmp_path / "part"
    with pytest.raises(Failure):
        HttpxFetcher(range_bytes=4).fetch(ENTRY, destination)
    assert destination.read_bytes() == PAYLOAD[:4]
    HttpxFetcher(range_bytes=4).fetch(ENTRY, destination)
    assert ranges(requests)[-2:] == ["bytes=4-7", "bytes=8-9"]
    assert destination.read_bytes() == PAYLOAD


# From here on, against a server on this machine and no mocked transport.


@pytest.fixture(scope="module")
def certificate(tmp_path_factory: pytest.TempPathFactory) -> Certificate:
    return make_certificate(tmp_path_factory.mktemp("tls"))


@pytest.fixture
def trusted(certificate: Certificate, monkeypatch: pytest.MonkeyPatch) -> Certificate:
    """The certificate, in an environment that trusts it and has no proxy."""
    monkeypatch.setenv("SSL_CERT_FILE", str(certificate.cert))
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)
    # Set, and not only unset: the system's own proxy settings are read otherwise.
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.setenv(name, "127.0.0.1,localhost")
    return certificate


FILE_PATH = f"/owner/model/resolve/{ENTRY.revision}/sub/m.gguf"


def part_of(payload: bytes, request: Asked) -> Reply:
    """The range of `payload` the request asks for, as HTTP says."""
    asked = request.headers["range"].removeprefix("bytes=")
    first, last = (int(number) for number in asked.split("-"))
    last = min(last, len(payload) - 1)
    stated = {"Content-Range": f"bytes {first}-{last}/{len(payload)}"}
    return Reply(206, payload[first : last + 1], stated)


def test_a_fetch_against_a_local_server_continues_from_the_size_of_the_destination(
    trusted: Certificate, tmp_path: Path
) -> None:
    destination = tmp_path / "part"
    destination.write_bytes(PAYLOAD[:4])
    with https_host(trusted, partial(part_of, PAYLOAD)) as host:
        HttpxFetcher(range_bytes=4, host=host.url).fetch(ENTRY, destination)
    assert [r.headers["range"] for r in host.asked] == ["bytes=4-7", "bytes=8-9"]
    assert {r.path for r in host.asked} == {FILE_PATH}
    assert {r.headers["accept-encoding"] for r in host.asked} == {"identity"}
    assert destination.read_bytes() == PAYLOAD


def test_a_local_server_that_is_busy_is_asked_again_after_its_retry_after(
    trusted: Certificate, tmp_path: Path, waits: list[float]
) -> None:
    busy = [
        Reply(429, headers={"Retry-After": "7"}),
        Reply(503, headers={"Retry-After": "2"}),
    ]

    def answer(request: Asked) -> Reply:
        return busy.pop(0) if busy else part_of(PAYLOAD, request)

    with https_host(trusted, answer) as host:
        HttpxFetcher(host=host.url).fetch(ENTRY, tmp_path / "part")
    assert len(host.asked) == 3
    assert waits == [7.0, 2.0]
    assert (tmp_path / "part").read_bytes() == PAYLOAD


def test_a_body_a_local_server_cuts_short_is_asked_for_from_the_byte_it_reached(
    trusted: Certificate, tmp_path: Path
) -> None:
    cut: list[bool] = [True]

    def answer(request: Asked) -> Reply:
        whole = part_of(PAYLOAD, request)
        if cut:
            cut.pop()
            return replace(whole, body=whole.body[:5], length=len(whole.body))
        return whole

    with https_host(trusted, answer) as host:
        fetcher = HttpxFetcher(range_bytes=10, chunk_bytes=1, host=host.url)
        fetcher.fetch(ENTRY, tmp_path / "part")
    assert [r.headers["range"] for r in host.asked] == ["bytes=0-9", "bytes=5-9"]
    assert (tmp_path / "part").read_bytes() == PAYLOAD


@pytest.mark.parametrize("status", [200, 206])
def test_a_body_a_local_server_always_cuts_short_is_a_failure(
    status: int, trusted: Certificate, tmp_path: Path
) -> None:
    stated = {"Content-Range": "bytes 0-9/10"} if status == 206 else {}
    cut = Reply(status, b"", stated, length=len(PAYLOAD))
    with https_host(trusted, lambda request: cut) as host:
        fetcher = HttpxFetcher(range_bytes=10, retries=1, host=host.url)
        with pytest.raises(Failure) as raised:
            fetcher.fetch(ENTRY, tmp_path / "part")
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.message == "the connection to the host failed"
    assert len(host.asked) == 2


LONG = PAYLOAD * 100
PACKED = gzip.compress(LONG)


@pytest.mark.parametrize("status", [200, 206])
@pytest.mark.parametrize(
    "body", [PACKED, PACKED[: len(PACKED) // 2]], ids=["whole", "cut"]
)
def test_a_body_a_local_server_compresses_though_asked_not_to_is_refused(
    status: int, body: bytes, trusted: Certificate, tmp_path: Path
) -> None:
    stated = {"Content-Encoding": "gzip"}
    if status == 206:
        stated["Content-Range"] = f"bytes 0-{len(LONG) - 1}/{len(LONG)}"
    with https_host(trusted, lambda request: Reply(status, body, stated)) as host:
        with pytest.raises(Failure) as raised:
            HttpxFetcher(host=host.url).fetch(ENTRY, tmp_path / "part")
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert "compressed" in raised.value.message
    assert len(host.asked) == 1
    assert not (tmp_path / "part").exists()


def test_a_compressed_answer_leaves_what_was_on_disk(
    trusted: Certificate, tmp_path: Path
) -> None:
    destination = tmp_path / "part"
    destination.write_bytes(LONG[:4])
    packed = Reply(200, PACKED, {"Content-Encoding": "gzip"})
    with https_host(trusted, lambda request: packed) as host:
        with pytest.raises(Failure):
            HttpxFetcher(host=host.url).fetch(ENTRY, destination)
    assert destination.read_bytes() == LONG[:4]


def test_a_redirect_of_a_local_server_carries_the_range(
    trusted: Certificate, tmp_path: Path
) -> None:
    def answer(request: Asked) -> Reply:
        if request.path == FILE_PATH:
            return Reply(302, headers={"Location": "/content"})
        return part_of(PAYLOAD, request)

    with https_host(trusted, answer) as host:
        HttpxFetcher(range_bytes=4, host=host.url).fetch(ENTRY, tmp_path / "part")
    assert [(r.path, r.headers["range"]) for r in host.asked[:2]] == [
        (FILE_PATH, "bytes=0-3"),
        ("/content", "bytes=0-3"),
    ]
    assert (tmp_path / "part").read_bytes() == PAYLOAD


def test_a_redirect_to_another_https_host_carries_only_range_and_accept_encoding(
    trusted: Certificate, tmp_path: Path
) -> None:
    with https_host(trusted, partial(part_of, PAYLOAD)) as content:
        elsewhere = content.url.replace("127.0.0.1", "localhost") + "/content"
        sent_on = Reply(302, headers={"Location": elsewhere, "Set-Cookie": "a=secret"})
        with https_host(trusted, lambda request: sent_on) as first:
            fetcher = HttpxFetcher(range_bytes=4, host=first.url)
            fetcher.fetch(ENTRY, tmp_path / "part")
    assert [r.headers["range"] for r in content.asked] == [
        "bytes=0-3",
        "bytes=4-7",
        "bytes=8-9",
    ]
    for request in content.asked:
        names = {name.lower() for name in request.headers}
        # Nothing of the fetcher's own but the two, and nothing that says who asks.
        every_request_has = {"host", "accept", "connection", "user-agent"}
        assert names - every_request_has == {"range", "accept-encoding"}
        assert request.headers["accept-encoding"] == "identity"
    assert (tmp_path / "part").read_bytes() == PAYLOAD


def test_a_cookie_set_while_redirecting_is_not_sent_back(
    trusted: Certificate, tmp_path: Path
) -> None:
    def answer(request: Asked) -> Reply:
        if request.path == FILE_PATH:
            # For every path of this host, so that the client would send it back.
            cookie = "session=secret; Path=/; Secure"
            return Reply(302, headers={"Location": "/content", "Set-Cookie": cookie})
        return part_of(PAYLOAD, request)

    with https_host(trusted, answer) as host:
        HttpxFetcher(range_bytes=4, host=host.url).fetch(ENTRY, tmp_path / "part")
    # The redirected requests, and those for the later ranges.
    assert len(host.asked) == 6
    assert [r.headers["cookie"] for r in host.asked] == [None] * 6


def test_a_redirect_to_a_plain_address_is_refused_and_never_connected_to(
    trusted: Certificate, tmp_path: Path
) -> None:
    with socket.create_server(("127.0.0.1", 0)) as plain:
        location = f"http://127.0.0.1:{plain.getsockname()[1]}/content"
        sent_on = Reply(302, headers={"Location": location})
        with https_host(trusted, lambda request: sent_on) as host:
            with pytest.raises(Failure) as raised:
                HttpxFetcher(host=host.url).fetch(ENTRY, tmp_path / "part")
        plain.setblocking(False)
        with pytest.raises(BlockingIOError):
            plain.accept()
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert "not HTTPS" in raised.value.message


def test_the_module_states_the_redirect_rule() -> None:
    stated = " ".join((httpx_fetcher.__doc__ or "").split())
    assert "a redirect is followed to any host, over HTTPS only" in stated
    assert "has the Range and the Accept-Encoding it was asked with" in stated
    assert "no cookie and no credential" in stated
    assert "SHA-256 the store checks is the safeguard" in stated
