"""A deterministic embedder for offline tests. Its vectors carry no meaning."""

import hashlib
from collections.abc import Sequence

import numpy as np

from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.vector_checks import require_texts


def fake_fingerprint(dimension: int = 8) -> EncoderFingerprint:
    return EncoderFingerprint(
        model_name="fake/model",
        model_digest="digest",
        quantization="none",
        backend_name="fake",
        backend_version="1",
        dimension=dimension,
        text_convention="raw",
        dtype="float32",
    )


class FakeEmbedder:
    """Query vectors differ from the vectors of the same text stored."""

    def __init__(
        self, dimension: int = 8, aliases: dict[str, str] | None = None
    ) -> None:
        self.fingerprint = fake_fingerprint(dimension)
        # Texts that must get the same vector as another text.
        self.aliases = aliases or {}
        self.calls: list[list[str]] = []
        self.query_calls: list[list[str]] = []

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        self.calls.append(list(texts))
        return self._rows(texts, "")

    def encode_query(self, texts: Sequence[str]) -> np.ndarray:
        self.query_calls.append(list(texts))
        return self._rows(texts, "query:")

    def _rows(self, texts: Sequence[str], prefix: str) -> np.ndarray:
        require_texts(texts)
        rows = np.empty((len(texts), self.fingerprint.dimension), np.float32)
        for index, text in enumerate(texts):
            named = prefix + self.aliases.get(text, text)
            seed = int.from_bytes(hashlib.sha256(named.encode()).digest()[:8])
            row = np.random.default_rng(seed).standard_normal(rows.shape[1])
            rows[index] = row / np.linalg.norm(row)
        return rows
