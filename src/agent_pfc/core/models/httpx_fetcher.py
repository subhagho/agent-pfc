"""The ModelFetcher that downloads from Hugging Face over HTTPS, with httpx.

The one module of this package that knows the host and the library. It asks for
the pinned revision and follows where the host sends that request, which for a
large file is a content server.

The redirect rule: a redirect is followed to any host, over HTTPS only. The
request sent on has the Range and the Accept-Encoding it was asked with, beside
what every request has (Host, Accept, Connection and User-Agent), and no cookie
and no credential. Nothing here vouches for the host it reaches: the SHA-256 the
store checks is the safeguard for where the bytes come from.

A file is asked for in ranges, because a proxy may hold back one answer of
several gigabytes for good, and a range that fails is asked for again from the
last byte written, as is one a busy host turns away. A destination that already
holds the start of the file is continued after those bytes. It does not check
the bytes: the store does.
"""

import re
import time
from pathlib import Path, PurePath
from typing import BinaryIO
from urllib.parse import quote

import httpx

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry

PROVIDER = "huggingface"
HOST = "https://huggingface.co"
RANGE_BYTES = 64 * 1024 * 1024
RETRIES = 3
RETRY_WAIT_SECONDS = 2.0
# The longest a host's Retry-After is followed for.
MAX_RETRY_AFTER_SECONDS = 60.0

_CONTENT_RANGE = re.compile(r"bytes (\d+)-(\d+)/(\d+)")
_WHOLE_SECONDS = re.compile(r"[0-9]+")


class HttpxFetcher:
    """Downloads the file of an entry to its destination, with no credentials."""

    def __init__(
        self,
        timeout: float = 30.0,
        chunk_bytes: int = 1_048_576,
        range_bytes: int = RANGE_BYTES,
        retries: int = RETRIES,
        retry_wait: float = RETRY_WAIT_SECONDS,
        max_retry_after: float = MAX_RETRY_AFTER_SECONDS,
        host: str = HOST,
    ) -> None:
        if (
            range_bytes < 1
            or chunk_bytes < 1
            or retries < 0
            or retry_wait < 0
            or max_retry_after < 0
        ):
            raise Failure(
                FailureKind.INVALID_CONFIGURATION,
                "the sizes and the retries of a download cannot be negative or zero",
            )
        # How long to wait without a byte, not for the whole file.
        self._timeout = timeout
        # How much is written at once, and how much is asked for at once.
        self._chunk_bytes = chunk_bytes
        self._range_bytes = range_bytes
        # How often one range is asked for again before the download fails.
        self._retries = retries
        self._retry_wait = retry_wait
        self._max_retry_after = max_retry_after
        # Where the pinned files are asked for.
        self._host = host

    def fetch(self, entry: ManifestEntry, destination: PurePath) -> None:
        """Write the file of `entry` to `destination`.

        Bytes already there are taken as the start of the file, and the download
        continues after them. It starts again from zero when the host answers
        that range with 416, or ignores ranges and sends the whole file. What
        was written stays when the download fails.

        An error of writing the file is left as the OSError it is. A range that
        times out or breaks off is asked for again from the last byte written, up
        to `retries` times for each range; a range that is whole starts the count
        again for the next. A range answered 429 or 5xx counts the same way and
        is asked for again after the seconds the host's Retry-After states, at
        most `max_retry_after`, or after `retry_wait` when it states none.

        A compressed answer is refused: a decoder takes a cut stream as a whole
        one, so part of a file would pass for all of it.
        """
        if entry.provider != PROVIDER:
            raise Failure(
                FailureKind.INVALID_CONFIGURATION,
                f"no download is supported from the provider {entry.provider}",
            )
        url = (
            f"{self._host}/{quote(entry.model)}/resolve/"
            f"{quote(entry.revision, safe='')}/{quote(entry.file)}"
        )
        client = self._client()
        try:
            with client, _Output(Path(destination)) as output:
                self._download(client, url, output)
        except httpx.TimeoutException:
            raise _failed("the host did not answer in time") from None
        except (httpx.HTTPError, httpx.InvalidURL):
            raise _failed("the connection to the host failed") from None

    def _client(self) -> httpx.Client:
        """The client, which takes the proxy and certificate settings of the host."""
        try:
            return httpx.Client(
                timeout=self._timeout,
                follow_redirects=True,
                # Run for each request, a redirected one too, before it is sent.
                event_hooks={"request": [_guard]},
            )
        except (ImportError, ValueError):
            # A proxy of a kind that is not supported, or without its package.
            raise _failed(
                "the proxy settings of the environment cannot be used"
            ) from None
        except OSError:
            # A certificate file that is missing or unreadable.
            raise _failed(
                "the certificate settings of the environment cannot be used"
            ) from None

    def _download(self, client: httpx.Client, url: str, output: "_Output") -> None:
        """Ask for range after range until the whole file is written."""
        failures = 0
        while output.total is None or output.position < output.total:
            try:
                self._range(client, url, output)
                failures = 0
            except httpx.TransportError:
                # Every attempt counts, whatever it wrote, until a range is whole.
                failures += 1
                if failures > self._retries:
                    raise
                time.sleep(self._retry_wait)
            except _Busy as busy:
                failures += 1
                if failures > self._retries:
                    raise _failed(
                        f"the host answered with status {busy.status}"
                    ) from None
                time.sleep(busy.wait)

    def _range(self, client: httpx.Client, url: str, output: "_Output") -> None:
        """Write the next range. The size of the file is kept as soon as the first
        answer states it, so that a range asked for again is held to it."""
        start = output.position
        last = start + self._range_bytes - 1
        if output.total is not None:
            last = min(last, output.total - 1)
        headers = {
            # The bytes of the file as they are, which the pin is of.
            "Accept-Encoding": "identity",
            "Range": f"bytes={start}-{last}",
        }
        with client.stream("GET", url, headers=headers) as response:
            status = response.status_code
            if status in (401, 403):
                raise _failed(f"access was refused (status {status})")
            encoding = response.headers.get("content-encoding", "").strip().lower()
            if status in (200, 206) and encoding not in ("", "identity"):
                # Before anything on disk is touched.
                raise _failed("the host compressed the file, though asked not to")
            if status == 200:
                # The host does not do ranges: the whole file, from the start.
                output.restart()
                self._write(response, output, None)
                output.total = output.position
                return
            if status == 416 and output.found and output.total is None:
                # The bytes on disk reach the end of the file, or pass it. Once
                # only: after this nothing on disk is being continued.
                output.restart()
                return
            if status == 429 or 500 <= status <= 599:
                stated = response.headers.get("retry-after")
                raise _Busy(
                    status,
                    _wait_for(stated, self._retry_wait, self._max_retry_after),
                )
            if status != 206:
                raise _failed(f"the host answered with status {status}")
            end, output.total = _checked_range(response, start, last, output.total)
            self._write(response, output, end - start + 1)

    def _write(
        self, response: httpx.Response, output: "_Output", expected: int | None
    ) -> None:
        output.open()
        written = 0
        for chunk in response.iter_bytes(self._chunk_bytes):
            written += len(chunk)
            if expected is not None and written > expected:
                raise _failed("the host sent more than the range it was asked for")
            output.write(chunk)
        if expected is not None and written < expected:
            # Stopped early, as a broken transfer: asked for again from here.
            raise httpx.ReadError("the range ended early")


class _Busy(Exception):
    """The host turned a range away for now, and may answer it later."""

    def __init__(self, status: int, wait: float) -> None:
        super().__init__(status, wait)
        self.status = status
        # How long to leave it before asking again.
        self.wait = wait


def _wait_for(retry_after: str | None, plain: float, cap: float) -> float:
    """The seconds of a Retry-After stated in whole seconds, no more than `cap`;
    `plain` when there is none, or it is a date or anything else."""
    if retry_after is None or not _WHOLE_SECONDS.fullmatch(retry_after):
        return plain
    # float, not int: it takes any number of digits, and min cuts it down.
    return min(float(retry_after), cap)


def _checked_range(
    response: httpx.Response, start: int, last: int, total: int | None
) -> tuple[int, int]:
    """The last byte and the size of the file the answer states, if the range
    starts where it was asked to and goes no further."""
    found = _CONTENT_RANGE.fullmatch(response.headers.get("content-range", ""))
    if found is None:
        raise _failed("the host answered a range without saying which")
    first, end, size = (int(part) for part in found.groups())
    if first != start or end < first or end > last or end >= size:
        raise _failed("the host answered a range other than the one asked for")
    if total is not None and size != total:
        raise _failed("the size of the file changed while it was downloaded")
    return end, size


class _Output:
    """The destination, created or added to when the first answer is accepted."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._file: BinaryIO | None = None
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            size = 0
        # The bytes an earlier download left, which this one continues.
        self.found = size
        self.position = size
        # The size of the whole file, once an answer has stated it.
        self.total: int | None = None

    def __enter__(self) -> "_Output":
        return self

    def __exit__(self, *_: object) -> None:
        if self._file is not None:
            self._file.close()

    def open(self) -> BinaryIO:
        if self._file is None:
            self._file = open(self._path, "ab" if self.position else "wb")
        return self._file

    def write(self, data: bytes) -> None:
        self.open().write(data)
        self.position += len(data)

    def restart(self) -> None:
        """Drop what is on disk, to take the file again from its first byte."""
        if self.position:
            file = self.open()
            file.seek(0)
            file.truncate()
        self.found = 0
        self.position = 0
        self.total = None


def _guard(request: httpx.Request) -> None:
    if request.url.scheme != "https":
        raise _failed("the host redirected to an address that is not HTTPS")
    # The host may set a cookie while redirecting; nothing of it is sent back.
    request.headers.pop("cookie", None)


def _failed(message: str) -> Failure:
    return Failure(FailureKind.BACKEND_FAILED, message)
