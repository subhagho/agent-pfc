"""A download whose process is killed part way, and the run after it: the store
and the HTTPS fetcher, against a server on this machine."""

import hashlib
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from https_host import Asked, Reply, https_host, make_certificate, part_of

import agent_pfc

PAYLOAD = bytes(range(256)) * 16_384  # 4 MiB
RANGE = 1_048_576
SHA256 = hashlib.sha256(PAYLOAD).hexdigest()

# One ensure of the model, in a process of its own.
DOWNLOAD = """
import sys
from pathlib import Path

from agent_pfc.core.common.models import ManifestEntry
from agent_pfc.core.common.settings import ModelChoice, ModelMode
from agent_pfc.core.models.httpx_fetcher import HttpxFetcher
from agent_pfc.core.models.manifest import ModelManifest
from agent_pfc.core.models.store import LocalModelStore

model_dir, host, sha256, range_bytes = sys.argv[1:5]
names = {"provider": "huggingface", "model": "owner/model", "file": "m.gguf"}
pin = ManifestEntry(revision="a" * 40, sha256=sha256, **names)
fetcher = HttpxFetcher(range_bytes=int(range_bytes), host=host)
store = LocalModelStore(Path(model_dir), ModelManifest((pin,)), fetcher)
store.ensure(ModelChoice(mode=ModelMode.LOCAL, **names))
"""


def environment(certificate: Path) -> dict[str, str]:
    """One that finds this checkout, trusts the certificate and uses no proxy."""
    kept = {
        name: value
        for name, value in os.environ.items()
        if not name.lower().endswith("_proxy")
    }
    return {
        **kept,
        "PYTHONPATH": str(Path(agent_pfc.__file__).parents[1]),
        "SSL_CERT_FILE": str(certificate),
        # Set, and not only unset: the system's own proxy settings are read
        # otherwise.
        "NO_PROXY": "127.0.0.1,localhost",
    }


def test_a_download_killed_part_way_is_continued_by_the_next_run(
    tmp_path: Path,
) -> None:
    certificate = make_certificate(tmp_path)
    stalled, released = threading.Event(), threading.Event()

    def answer(request: Asked) -> Reply:
        # The first run gets two ranges, and no answer to its third.
        third = request.headers["range"].startswith(f"bytes={2 * RANGE}-")
        if third and not stalled.is_set():
            stalled.set()
            released.wait(60)
        return part_of(PAYLOAD, request)

    model_dir = tmp_path / "models"
    folder = model_dir / "huggingface" / "owner" / "model"
    part = folder / f"m.gguf.{SHA256[:16]}.part"
    with https_host(certificate, answer) as host:
        command = [sys.executable, "-c", DOWNLOAD, str(model_dir), host.url]
        command += [SHA256, str(RANGE)]
        env = environment(certificate.cert)
        first = subprocess.Popen(command, env=env)
        try:
            assert stalled.wait(30)
            first.kill()
            first.wait(30)
            left = part.read_bytes()
            asked_before = len(host.asked)
            subprocess.run(command, env=env, check=True, timeout=60)
        finally:
            released.set()
            first.kill()
            first.wait()
    # What the killed run had written out is the start of the file.
    assert RANGE <= len(left) <= 2 * RANGE
    assert PAYLOAD.startswith(left)
    resumed = host.asked[asked_before]
    assert resumed.headers["range"].startswith(f"bytes={len(left)}-")
    assert (folder / "m.gguf").read_bytes() == PAYLOAD
    assert not part.exists()
