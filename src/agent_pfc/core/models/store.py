"""The local store of model files, each checked against its pin.

A file is kept at model_dir/provider/model/file and hashed on every call:
nothing about an earlier check is remembered. A download goes to
<file>.<start of the pin's checksum>.part under a lock on <file>.lock, and takes
the final name only after it has the pinned checksum. A .part left by a download
that stopped is kept: a whole one is taken as it is and a shorter one is
continued. One left for another pin of the file is removed by the next download.
"""

import contextlib
import hashlib
import os
import re
from pathlib import Path, PurePath

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import (
    ManifestEntry,
    ModelFetcher,
    VerifiedModel,
)
from agent_pfc.core.common.settings import ModelChoice
from agent_pfc.core.models.lock import require_seconds, try_lock
from agent_pfc.core.models.manifest import ModelManifest
from agent_pfc.core.utils.files import FileIdentity, file_identity

# How long to wait for another process's download: enough for the largest pinned
# file at about 1 MB a second. A process that dies frees its lock at once.
LOCK_WAIT_SECONDS = 3600.0
# How much of the pin's checksum the name of a .part holds. The whole of it is
# checked before the file takes its final name.
_PIN_IN_NAME = 16


class LocalModelStore:
    """The ModelStore for one model folder."""

    def __init__(
        self,
        model_dir: PurePath,
        manifest: ModelManifest,
        fetcher: ModelFetcher,
        *,
        lock_wait: float = LOCK_WAIT_SECONDS,
    ) -> None:
        self._model_dir = Path(model_dir)
        self._manifest = manifest
        self._fetcher = fetcher
        self._lock_wait = require_seconds(lock_wait)

    def ensure(self, choice: ModelChoice) -> VerifiedModel:
        """The file of `choice`, whose SHA-256 equals its pin."""
        # Refuses an external or unlisted choice before anything is touched.
        pin = self._manifest.pin_for(choice)
        path = self._model_dir / pin.provider / pin.model / pin.file
        identity = _verified(path, pin) or self._download(pin, path)
        return VerifiedModel(path=path, sha256=pin.sha256, identity=identity)

    def _download(self, pin: ManifestEntry, path: Path) -> FileIdentity:
        """Put the pinned file at `path`, leaving what is there if that fails."""
        # Named for the pin, so that the bytes of another pin are not continued.
        part = path.with_name(f"{path.name}.{pin.sha256[:_PIN_IN_NAME]}.part")
        lock = path.with_name(f"{path.name}.lock")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with try_lock(lock, wait=self._lock_wait) as held:
                if not held:
                    raise _failed(pin, "has a download in progress")
                # Another process may have finished while this one waited.
                if identity := _verified(path, pin):
                    return identity
                _remove_other_parts(path, part)
                # Never written through: it would change the file it points at.
                if part.is_symlink():
                    part.unlink()
                # A download that stopped after the last byte left the whole file.
                identity = _verified(part, pin) or self._complete(pin, part)
                # A rename leaves the identity as it is.
                os.replace(part, path)
                return identity
        except OSError:
            raise _failed(pin, "cannot be written") from None

    def _complete(self, pin: ManifestEntry, part: Path) -> FileIdentity:
        """Fetch what `part` lacks; a Failure unless it then holds the pinned file."""
        # With the lock held, a .part is from a download that stopped.
        continued = part.is_file() and part.stat().st_size > 0
        identity = self._fetch_checked(pin, part)
        # The bytes found may be what was wrong: once, from zero.
        if identity is None and continued:
            identity = self._fetch_checked(pin, part)
        if identity is not None:
            return identity
        raise _failed(pin, "was downloaded with the wrong checksum")

    def _fetch_checked(self, pin: ManifestEntry, part: Path) -> FileIdentity | None:
        """Fetch into `part`; its identity if it then holds the pinned file.

        A wrong file is removed. A fetch that fails leaves what it wrote.
        """
        self._fetch(pin, part)
        identity = _verified(part, pin)
        if identity is None:
            part.unlink(missing_ok=True)
        return identity

    def _fetch(self, pin: ManifestEntry, destination: Path) -> None:
        try:
            self._fetcher.fetch(pin, destination)
        except Failure as failure:
            # The same kind and reason, under the name of the model.
            problem = f"could not be downloaded: {failure.message}"
            raise _failed(pin, problem, failure.kind) from None


def _remove_other_parts(path: Path, part: Path) -> None:
    """Remove what downloads of other pins of `path` left, which nothing continues.

    Only with the lock of `path` held. One that cannot be removed is left.
    """
    pinned = rf"(\.[0-9a-f]{{{_PIN_IN_NAME}}})?\.part"
    left = re.compile(re.escape(path.name) + pinned)
    for other in path.parent.iterdir():
        if other != part and left.fullmatch(other.name):
            with contextlib.suppress(OSError):
                other.unlink()


def _verified(path: Path, pin: ManifestEntry) -> FileIdentity | None:
    """The identity of the file at `path` if it has the pinned checksum, else None.

    Taken before the file is read, so that a change made while it is read, or
    later, gives another identity.
    """
    try:
        identity = file_identity(path)
    except FileNotFoundError:
        return None
    except OSError:
        raise _failed(pin, "cannot be read") from None
    return identity if _digest(path, pin) == pin.sha256 else None


def _digest(path: Path, pin: ManifestEntry) -> str | None:
    """The SHA-256 of the file at `path`, read in blocks; None if there is none."""
    try:
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    except FileNotFoundError:
        return None
    except OSError:
        # No OS text: it can name a path outside the model folder.
        raise _failed(pin, "cannot be read") from None


def _failed(
    pin: ManifestEntry,
    problem: str,
    kind: FailureKind = FailureKind.BACKEND_FAILED,
) -> Failure:
    return Failure(kind, f"model {pin.provider}/{pin.model} {problem}")
