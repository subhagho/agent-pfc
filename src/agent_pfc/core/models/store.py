"""The local store of model files, each checked against its pin.

A file is kept at model_dir/provider/model/file and hashed on every call:
nothing about an earlier check is remembered.
"""

import hashlib
from pathlib import Path, PurePath

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry, ModelFetcher
from agent_pfc.core.common.settings import ModelChoice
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
            raise _failed(pin, "is not present with the pinned checksum")
        return path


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


def _failed(pin: ManifestEntry, problem: str) -> Failure:
    return Failure(
        FailureKind.BACKEND_FAILED, f"model {pin.provider}/{pin.model} {problem}"
    )
