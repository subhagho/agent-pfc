"""The ModelFetcher that downloads from Hugging Face over HTTPS, with httpx.

The one module of this package that knows the host and the library. It asks for
the pinned revision and follows where the host sends that request, which for a
large file is a content server, over HTTPS only. It does not check the bytes:
the store does.
"""

from pathlib import PurePath
from urllib.parse import quote

import httpx

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry

PROVIDER = "huggingface"
HOST = "https://huggingface.co"


class HttpxFetcher:
    """Streams the file of an entry to its destination, with no credentials."""

    def __init__(self, timeout: float = 30.0, chunk_bytes: int = 1_048_576) -> None:
        # How long to wait without a byte, not for the whole file.
        self._timeout = timeout
        self._chunk_bytes = chunk_bytes

    def fetch(self, entry: ManifestEntry, destination: PurePath) -> None:
        """Write the file of `entry` to `destination`.

        An error of writing the file is left as the OSError it is.
        """
        if entry.provider != PROVIDER:
            raise Failure(
                FailureKind.INVALID_CONFIGURATION,
                f"no download is supported from the provider {entry.provider}",
            )
        url = (
            f"{HOST}/{quote(entry.model)}/resolve/"
            f"{quote(entry.revision, safe='')}/{quote(entry.file)}"
        )
        client = self._client()
        try:
            with (
                client,
                # The bytes of the file as they are, which the pin is of.
                client.stream(
                    "GET", url, headers={"Accept-Encoding": "identity"}
                ) as response,
            ):
                self._save(response, destination)
        except httpx.TimeoutException:
            raise _failed("the host did not answer in time") from None
        except (httpx.HTTPError, httpx.InvalidURL):
            raise _failed("the connection to the host failed") from None

    def _client(self) -> httpx.Client:
        """The client; it takes the proxy and certificate settings of the environment."""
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

    def _save(self, response: httpx.Response, destination: PurePath) -> None:
        status = response.status_code
        if status in (401, 403):
            raise _failed(f"access was refused (status {status})")
        if status != 200:
            raise _failed(f"the host answered with status {status}")
        with open(destination, "wb") as target:
            for chunk in response.iter_bytes(self._chunk_bytes):
                target.write(chunk)


def _guard(request: httpx.Request) -> None:
    if request.url.scheme != "https":
        raise _failed("the host redirected to an address that is not HTTPS")
    # The host may set a cookie while redirecting; nothing of it is sent back.
    request.headers.pop("cookie", None)


def _failed(message: str) -> Failure:
    return Failure(FailureKind.BACKEND_FAILED, message)
