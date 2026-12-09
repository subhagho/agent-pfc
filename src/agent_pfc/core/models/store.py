"""The local store of model files, each checked against its pin.

A file is kept at model_dir/provider/model/file and hashed on every call:
nothing about an earlier check is remembered. A download goes to <file>.part
under a lock on <file>.lock, and takes the final name only after it has the
pinned checksum.
"""

import hashlib
import os
from contextlib import suppress
from pathlib import Path, PurePath

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry, ModelFetcher
from agent_pfc.core.common.settings import ModelChoice
from agent_pfc.core.models.lock import try_lock
from agent_pfc.core.models.manifest import ModelManifest


class LocalModelStore:
    """The ModelStore for one model folder."""

    def __init__(
        self, model_dir: PurePath, manifest: ModelManifest, fetcher: ModelFetcher
    ) -> None:
        self._model_dir = Path(model_dir)
        self._manifest = manifest
        self._fetcher = fetcher

    def ensure(self, choice: ModelChoice) -> PurePath:
        """The path of the file of `choice`, whose SHA-256 equals its pin."""
        # Refuses an external or unlisted choice before anything is touched.
        pin = self._manifest.pin_for(choice)
        path = self._model_dir / pin.provider / pin.model / pin.file
        if _digest(path, pin) != pin.sha256:
            self._download(pin, path)
        return path

    def _download(self, pin: ManifestEntry, path: Path) -> None:
        """Put the pinned file at `path`, leaving what is there if that fails."""
        part = path.with_name(f"{path.name}.part")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with try_lock(path.with_name(f"{path.name}.lock")) as held:
                if not held:
                    raise _failed(pin, "has a download in progress")
                # Another process may have finished while this one waited.
                if _digest(path, pin) == pin.sha256:
                    return
                # With the lock held, a .part is left from a download that died.
                part.unlink(missing_ok=True)
                part.open("xb").close()
                try:
                    self._fetch(pin, part)
                    if _digest(part, pin) != pin.sha256:
                        raise _failed(pin, "was downloaded with the wrong checksum")
                    os.replace(part, path)
                finally:
                    # Gone after a successful replace. A failure to remove it
                    # must not hide the failure being raised.
                    with suppress(OSError):
                        part.unlink(missing_ok=True)
        except OSError:
            raise _failed(pin, "cannot be written") from None

    def _fetch(self, pin: ManifestEntry, destination: Path) -> None:
        try:
            self._fetcher.fetch(pin, destination)
        except Failure as failure:
            # The same kind and reason, under the name of the model.
            problem = f"could not be downloaded: {failure.message}"
            raise _failed(pin, problem, failure.kind) from None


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
