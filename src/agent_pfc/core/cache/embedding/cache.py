"""Vectors kept on disk, served in front of any embedder."""

import hashlib
import json
import os
import tempfile
import zipfile
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path

import numpy as np

from agent_pfc.core.common.embedding import Embedder, EncoderFingerprint
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.vector_checks import require_texts, vector_fault


def cache_key(fingerprint: EncoderFingerprint, text: str, query: bool = False) -> str:
    """Covers the identity, the text and whether it is a query, so a query and
    a stored text never share a vector."""
    payload = json.dumps([asdict(fingerprint), text, query], sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class CachedEmbedder:
    """Serves stored vectors and asks the inner embedder only for the rest.

    The cache only saves work: a directory that cannot be read or written never
    fails a call.
    """

    def __init__(self, inner: Embedder, directory: Path) -> None:
        self._inner = inner
        self._directory = directory

    @property
    def fingerprint(self) -> EncoderFingerprint:
        return self._inner.fingerprint

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        return self._serve(texts, query=False)

    def encode_query(self, texts: Sequence[str]) -> np.ndarray:
        return self._serve(texts, query=True)

    def _serve(self, texts: Sequence[str], query: bool) -> np.ndarray:
        require_texts(texts)
        keys = [cache_key(self.fingerprint, text, query) for text in texts]
        rows: dict[str, np.ndarray] = {}
        missing: dict[str, str] = {}
        for key, text in zip(keys, texts):
            stored = self._read(key)
            if stored is None:
                missing[key] = text
            else:
                rows[key] = stored
        if missing:
            rows.update(self._encode_and_store(missing, query))
        if not keys:
            return np.empty((0, self.fingerprint.dimension), self.fingerprint.dtype)
        return np.stack([rows[key] for key in keys])

    def _encode_and_store(
        self, missing: dict[str, str], query: bool
    ) -> dict[str, np.ndarray]:
        inner = self._inner.encode_query if query else self._inner.encode
        produced = inner(list(missing.values()))
        if len(produced) != len(missing):
            raise Failure(
                FailureKind.BACKEND_FAILED,
                f"embedder returned {len(produced)} rows for {len(missing)} texts",
            )
        # Check every row before writing any, so a bad batch leaves no entry.
        for row in produced:
            fault = vector_fault(row, self.fingerprint)
            if fault:
                raise Failure(
                    FailureKind.BACKEND_FAILED,
                    f"embedder returned a bad vector: {fault}",
                )
        rows = dict(zip(missing, produced))
        for key, row in rows.items():
            self._write(key, row)
        return rows

    def _path(self, key: str) -> Path:
        return self._directory / f"{key}.npy"

    def _read(self, key: str) -> np.ndarray | None:
        """The stored vector, or None if it is absent or unusable."""
        try:
            row = np.load(self._path(key), allow_pickle=False)
        except (OSError, ValueError, EOFError, zipfile.BadZipFile):
            return None
        if not isinstance(row, np.ndarray) or vector_fault(row, self.fingerprint):
            return None
        return row

    def _write(self, key: str, row: np.ndarray) -> None:
        """Keeps the vector if the directory allows it."""
        with suppress(OSError):
            self._store(key, row)

    def _store(self, key: str, row: np.ndarray) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(dir=self._directory, suffix=".tmp")
        temporary = Path(name)
        try:
            with os.fdopen(handle, "wb") as stream:
                np.save(stream, row, allow_pickle=False)
            os.replace(temporary, self._path(key))
        finally:
            temporary.unlink(missing_ok=True)
