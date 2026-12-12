"""A VerifiedModel for a test file, as the store would give it."""

from pathlib import Path

from agent_pfc.core.common.models import VerifiedModel
from agent_pfc.core.utils.files import FileIdentity, file_identity


def verified(file: Path, sha256: str = "0" * 64) -> VerifiedModel:
    """`file` as checked now; one that is not there gets an identity nothing has."""
    identity = file_identity(file) if file.exists() else FileIdentity(0, 0, 0, 0)
    return VerifiedModel(path=file, sha256=sha256, identity=identity)
