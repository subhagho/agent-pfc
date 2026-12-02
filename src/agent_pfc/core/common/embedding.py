"""The embedder contract and the identity of the model behind it."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_text


@dataclass(frozen=True, kw_only=True)
class EncoderFingerprint:
    """Everything known that can change the vector produced for a text.

    Two identities are equal only when every field is equal; an absent
    digest or quantization differs from a present one. Creating one checks its
    fields and raises an invalid_input Failure naming the field, never its value.
    """

    model_name: str  # provider/model
    backend_name: str
    backend_version: str
    dimension: int
    text_convention: str
    dtype: str
    # Absent when the backend cannot report them.
    model_digest: str | None = None
    quantization: str | None = None

    def __post_init__(self) -> None:
        for field in ("model_name", "backend_name", "backend_version", "text_convention"):
            require_text(field, getattr(self, field))
        for field in ("model_digest", "quantization"):
            if getattr(self, field) is not None:
                require_text(field, getattr(self, field))
        provider, _, model = self.model_name.partition("/")
        if not provider.strip() or not model.strip():
            raise _invalid("model_name must be provider/model")
        if (
            not isinstance(self.dimension, int)
            or isinstance(self.dimension, bool)
            or self.dimension < 1
        ):
            raise _invalid("dimension must be a whole number, one or more")
        dtype = _floating_dtype(self.dtype)
        if dtype is None:
            raise _invalid("dtype must name a floating point type of native byte order")
        # One spelling for each type, so that equal types give equal identities.
        object.__setattr__(self, "dtype", dtype.name)


class Embedder(Protocol):
    """Turns text into vectors that can be compared by similarity.

    Both methods take texts that each have a character that is not whitespace,
    and return one unit row per text, in input order, of the fingerprint's size
    and type; no texts give no rows.

    Errors, for either method:
      - invalid_input Failure when a text is blank. It names the position and
        never the text, and is raised before the backend is called.
      - backend_failed Failure when the backend cannot deliver every row as a
        valid vector.

    Postconditions:
      - All rows or none.
      - Vectors of `encode` and `encode_query` are comparable under one
        fingerprint.
      - Whatever a model needs added to a query is added by the implementation,
        never by the caller.
      - A change in what is added to either kind of text changes the
        fingerprint's text_convention.
    """

    @property
    def fingerprint(self) -> EncoderFingerprint: ...

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        """Vectors of text to be stored or compared as stored text."""
        ...

    def encode_query(self, texts: Sequence[str]) -> np.ndarray:
        """Vectors of the phrases of a query."""
        ...


def _floating_dtype(name: object) -> np.dtype | None:
    """The floating dtype `name` spells, in native byte order, or None."""
    try:
        dtype = np.dtype(name)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        return None
    return dtype if isinstance(name, str) and dtype.kind == "f" and dtype.isnative else None


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
