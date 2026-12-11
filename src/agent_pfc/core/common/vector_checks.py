"""The checks embedders and their caches apply to texts and vectors."""

from collections.abc import Sequence

import numpy as np

from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.failures import Failure, FailureKind

UNIT_NORM_TOLERANCE = 1e-4


def require_texts(texts: Sequence[str]) -> None:
    """Raise invalid_input at a blank or non-text item, naming its position only.

    A bare string or bytes is refused: it is not a batch of its characters.
    """
    if isinstance(texts, str | bytes):
        raise Failure(FailureKind.INVALID_INPUT, "texts must be a list of texts")
    for index, text in enumerate(texts):
        if not isinstance(text, str):
            raise Failure(FailureKind.INVALID_INPUT, f"text {index} must be text")
        if not text.strip():
            raise Failure(
                FailureKind.INVALID_INPUT, f"text {index} is empty or whitespace only"
            )


def vector_fault(row: np.ndarray, fingerprint: EncoderFingerprint) -> str | None:
    """Why `row` is not a valid vector of this encoder, or None if it is."""
    if row.shape != (fingerprint.dimension,):
        return f"shape {row.shape}, expected ({fingerprint.dimension},)"
    if row.dtype != np.dtype(fingerprint.dtype):
        return f"dtype {row.dtype}, expected {fingerprint.dtype}"
    if not np.isfinite(row).all():
        return "non-finite values"
    norm = float(np.linalg.norm(row))
    if abs(norm - 1.0) > UNIT_NORM_TOLERANCE:
        return f"norm {norm:.6f}, expected 1"
    return None
