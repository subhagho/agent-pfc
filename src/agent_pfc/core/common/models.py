"""The pin of a local model file, and what makes a local model present.

A ManifestEntry fixes one file of one model to a revision at its host and to the
SHA-256 of its bytes. A store makes a chosen model present and checked; a
fetcher obtains the bytes. Neither names a host or a library here.
"""

import re
from dataclasses import dataclass
from pathlib import PurePath
from typing import Protocol

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import ModelChoice, ModelMode
from agent_pfc.core.utils.files import FileIdentity

_REVISION = re.compile(r"[0-9a-f]{40}")
_SHA256 = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, kw_only=True)
class ManifestEntry:
    """A checked pin for one file of one model.

    The three names follow the rules of a local ModelChoice, which say where a
    download is kept, so an entry cannot lead out of the model folder.
    """

    provider: str
    model: str
    file: str
    # The full id of a commit at the host: 40 lowercase hexadecimal characters.
    # A branch or a short id can come to name other bytes, so neither is a pin.
    revision: str
    # The checksum of the file: 64 lowercase hexadecimal characters.
    sha256: str

    def __post_init__(self) -> None:
        try:
            ModelChoice(
                mode=ModelMode.LOCAL,
                provider=self.provider,
                model=self.model,
                file=self.file,
            )
        except Failure as failure:
            # The same message, which names the field and not the value.
            raise _invalid(failure.message) from None
        if not isinstance(self.revision, str) or not _REVISION.fullmatch(self.revision):
            raise _invalid("revision must be 40 lowercase hexadecimal characters")
        if not isinstance(self.sha256, str) or not _SHA256.fullmatch(self.sha256):
            raise _invalid("sha256 must be 64 lowercase hexadecimal characters")


@dataclass(frozen=True, kw_only=True)
class VerifiedModel:
    """A model file that was checked against its pin."""

    path: PurePath
    # The checksum the file was found to have, which is its pin's.
    sha256: str
    # Taken before the check read the file: a file that no longer has it has been
    # replaced or changed since.
    identity: FileIdentity


class ModelFetcher(Protocol):
    """Obtains the bytes of one pinned file.

    A fetch continues after the bytes it finds at the destination, taking them as
    the start of the file, or starts again from zero when it cannot. It does not
    check those bytes, so a wrong start can give a wrong file: a store checks.

    Errors:
      - backend_failed Failure when the host cannot be reached, refuses access
        (as for a gated model), answers with an error, or the transfer breaks off.
      - invalid_configuration Failure when the provider is not one it supports.
      - A message says why, and holds no path and no text of an underlying error:
        a store shows it to the user.

    Preconditions:
      - `destination` is absent, or holds what an earlier fetch of the same pin
        wrote there.

    Postconditions:
      - On return `destination` holds the whole file: what was found there, if
        it was continued, and the rest from the pinned revision.
      - A fetch that fails leaves what it wrote, for a later one to continue.
      - Nothing is read from any other revision or model.
    """

    def fetch(self, entry: ManifestEntry, destination: PurePath) -> None:
        """Write the file of `entry`, or the rest of it, to `destination`."""
        ...


class ModelStore(Protocol):
    """Makes a chosen local model present and checked.

    Errors:
      - invalid_configuration Failure when the choice is external or is not
        listed in the manifest.
      - backend_failed Failure when the download fails or is refused, the
        downloaded file's checksum differs from the pin, or the folder cannot be
        written. The message names the model and holds no path outside the model
        folder.

    Postconditions:
      - The returned file has been checked against the pin in this call.
      - A change of the file after that check read it shows in its identity, as far
        as a FileIdentity can tell.
      - A file that failed the check is not left under its final name.
      - No other model or revision is used on any failure.
      - Nothing about a verified file is kept between calls.
    """

    def ensure(self, choice: ModelChoice) -> VerifiedModel:
        """The file of `choice`, whose SHA-256 equals its pin."""
        ...


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_CONFIGURATION, message)
