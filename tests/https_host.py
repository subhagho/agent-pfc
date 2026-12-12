"""A host on this machine that answers GET over HTTPS, for tests of a download.

Its certificate is made by the openssl command; a client trusts it through
SSL_CERT_FILE.
"""

import shutil
import ssl
import subprocess
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest


@dataclass(frozen=True)
class Certificate:
    cert: Path
    key: Path


@dataclass(frozen=True)
class Asked:
    """One request the host got."""

    path: str
    headers: Message


@dataclass(frozen=True)
class Reply:
    status: int = 200
    body: bytes = b""
    headers: Mapping[str, str] = field(default_factory=dict)
    # The Content-Length to state when it is not the body's: more cuts it short.
    length: int | None = None


@dataclass(frozen=True)
class Host:
    url: str
    asked: list[Asked]


def part_of(payload: bytes, request: Asked) -> Reply:
    """The range of `payload` the request asks for, as HTTP says."""
    asked = request.headers["range"].removeprefix("bytes=")
    first, last = (int(number) for number in asked.split("-"))
    last = min(last, len(payload) - 1)
    stated = {"Content-Range": f"bytes {first}-{last}/{len(payload)}"}
    return Reply(206, payload[first : last + 1], stated)


def make_certificate(folder: Path) -> Certificate:
    """A certificate for 127.0.0.1 and localhost, good for a day.

    Skips the test when there is no openssl command.
    """
    openssl = shutil.which("openssl")
    if openssl is None:
        pytest.skip("the openssl command, which makes the certificate, is not found")
    made = Certificate(folder / "cert.pem", folder / "key.pem")
    command = [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1"]
    command += ["-keyout", str(made.key), "-out", str(made.cert)]
    command += ["-subj", "/CN=localhost"]
    for extension in (
        "subjectAltName=DNS:localhost,IP:127.0.0.1",
        "keyUsage=critical,digitalSignature,keyEncipherment,keyCertSign",
    ):
        command += ["-addext", extension]
    subprocess.run(command, check=True, capture_output=True, timeout=60)
    return made


@contextmanager
def https_host(
    certificate: Certificate, answer: Callable[[Asked], Reply]
) -> Iterator[Host]:
    """A server on a free port whose every GET is answered by `answer`."""
    asked: list[Asked] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            request = Asked(self.path, self.headers)
            asked.append(request)
            reply = answer(request)
            self.send_response(reply.status)
            for name, value in reply.headers.items():
                self.send_header(name, value)
            length = len(reply.body) if reply.length is None else reply.length
            self.send_header("Content-Length", str(length))
            self.end_headers()
            self.wfile.write(reply.body)

        def log_message(self, *args: Any) -> None:
            pass

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate.cert, certificate.key)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    # A handler that is still waiting must not hold up the end of a test.
    server.block_on_close = False
    server.socket = context.wrap_socket(server.socket, server_side=True)
    # Polls often for the shutdown, which each test would otherwise wait for.
    thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
    thread.start()
    try:
        yield Host(f"https://127.0.0.1:{server.server_address[1]}", asked)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
