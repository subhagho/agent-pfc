"""An Embedder that runs a local model through llama.cpp.

This is one of the two modules that import llama_cpp, which it does only when a
model is loaded. Everything the model needs that no other layer should know,
such as the text it wants before a query, is kept here.
"""

import json
import os
import threading
from collections.abc import Mapping, Sequence
from typing import Protocol, cast

import numpy as np

from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import VerifiedModel
from agent_pfc.core.common.settings import ComputeSettings
from agent_pfc.core.common.vector_checks import require_texts
from agent_pfc.core.runtime.compute import llama_options
from agent_pfc.core.runtime.context import require_loadable_context
from agent_pfc.core.runtime.errors import backend_failed as _failed
from agent_pfc.core.runtime.loading import accepting

BACKEND_NAME = "llama.cpp"

# What a model needs before a query text, by provider/model. A model that is not
# listed needs nothing. Qwen3 Embedding is trained on queries that state a task.
QUERY_PREFIXES: Mapping[str, str] = {
    "huggingface/Qwen/Qwen3-Embedding-0.6B-GGUF": (
        "Instruct: Given a short description of a coding situation, "
        "retrieve the stored instructions and facts that apply to it\nQuery: "
    ),
}


class _EmbeddingModel(Protocol):
    """What of llama.cpp's Llama this module uses; tests pass a fake."""

    def embed(self, input: list[str], *, truncate: bool) -> list[list[float]]: ...

    def tokenize(self, text: bytes) -> list[int]: ...


class LlamaEmbedder:
    """Unit vectors of text from a loaded embedding model, one call at a time."""

    def __init__(
        self,
        model_name: str,
        model: _EmbeddingModel,
        fingerprint: EncoderFingerprint,
        query_prefix: str,
        max_tokens: int,
    ) -> None:
        # The fingerprint must say what is added to a query, or vectors made with
        # another prefix could be mixed with these.
        if fingerprint.text_convention != query_convention(query_prefix):
            raise Failure(
                FailureKind.INVALID_INPUT,
                "the fingerprint's text_convention must name the query prefix",
            )
        if not isinstance(max_tokens, int) or isinstance(max_tokens, bool):
            raise Failure(FailureKind.INVALID_INPUT, "max_tokens must be a number")
        if max_tokens < 1:
            raise Failure(FailureKind.INVALID_INPUT, "max_tokens must be one or more")
        self._model_name = model_name
        self._model = model
        self._max_tokens = max_tokens
        self._fingerprint = fingerprint
        self._query_prefix = query_prefix
        self._lock = threading.Lock()

    @classmethod
    def load(
        cls,
        model_name: str,
        file: VerifiedModel,
        context_tokens: int,
        compute: ComputeSettings,
    ) -> "LlamaEmbedder":
        """Load the checked `file` for embedding.

        A text of more than `context_tokens` tokens, with its query prefix, is
        refused by encode and encode_query as invalid_input, never cut short.

        Raises a backend_failed Failure naming the model, and no path or library
        text, when llama.cpp is missing, cannot load the file, the file changed
        while it was loaded, or the model has no embedding size; an
        invalid_configuration Failure when the model was
        trained for fewer tokens than `context_tokens`; an invalid_input Failure
        when `compute` asks for more threads than the machine has cores.
        """
        try:
            # mypy may run where llama_cpp is not installed; it ships its own types.
            import llama_cpp  # type: ignore[import-not-found,unused-ignore]
        except (ImportError, OSError) as error:
            raise _failed(model_name, "llama.cpp is not available", error) from None
        try:
            require_loadable_context(llama_cpp, model_name, file.path, context_tokens)
            # llama.cpp cuts a text to its batch size, which is 512 unless told,
            # and a text must fit one physical batch: both are the context.
            model = llama_cpp.Llama(
                model_path=str(file.path),
                embedding=True,
                n_ctx=context_tokens,
                n_batch=context_tokens,
                n_ubatch=context_tokens,
                verbose=False,
                **llama_options(model_name, compute, os.cpu_count()),
            )
        except (ValueError, RuntimeError, OSError) as error:
            raise _failed(model_name, "could not be loaded", error) from None
        with accepting(model_name, file, model):
            try:
                size = model.n_embd()
            except (ValueError, RuntimeError, OSError) as error:
                raise _failed(model_name, "could not be loaded", error) from None
            if not isinstance(size, int) or isinstance(size, bool) or size < 1:
                raise _failed(model_name, "gives no embeddings")
            prefix = QUERY_PREFIXES.get(model_name, "")
            fingerprint = EncoderFingerprint(
                model_name=model_name,
                backend_name=BACKEND_NAME,
                backend_version=str(llama_cpp.__version__),
                dimension=size,
                text_convention=query_convention(prefix),
                dtype="float32",
                model_digest=file.sha256,
            )
            return cls(
                model_name,
                cast(_EmbeddingModel, model),
                fingerprint,
                prefix,
                context_tokens,
            )

    @property
    def fingerprint(self) -> EncoderFingerprint:
        return self._fingerprint

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        """Vectors of text to be stored or compared as stored text."""
        return self._embed(texts, "")

    def encode_query(self, texts: Sequence[str]) -> np.ndarray:
        """Vectors of the phrases of a query, with what the model needs before them."""
        return self._embed(texts, self._query_prefix)

    def _embed(self, texts: Sequence[str], prefix: str) -> np.ndarray:
        require_texts(texts)
        dimension = self._fingerprint.dimension
        if not texts:
            return np.empty((0, dimension), np.float32)
        inputs = [prefix + text for text in texts]
        try:
            with self._lock:
                # Counted as llama.cpp counts, so that none is cut short.
                sizes = [len(self._model.tokenize(i.encode("utf-8"))) for i in inputs]
                if all(size <= self._max_tokens for size in sizes):
                    raw = self._model.embed(inputs, truncate=False)
        except Exception as error:
            raise _failed(self._model_name, "failed to embed", error) from None
        for index, size in enumerate(sizes):
            if size > self._max_tokens:
                raise Failure(
                    FailureKind.INVALID_INPUT,
                    f"text {index} is longer than {self._max_tokens} tokens",
                )
        return self._unit_rows(raw, len(texts))

    def _unit_rows(self, raw: object, count: int) -> np.ndarray:
        """All rows, normalised, or a backend_failed Failure; never some."""
        dimension = self._fingerprint.dimension
        try:
            rows = np.asarray(raw, dtype=np.float64)
        except (TypeError, ValueError, OverflowError) as error:
            raise _failed(
                self._model_name, "gave vectors it cannot use", error
            ) from None
        if rows.shape != (count, dimension) or not np.isfinite(rows).all():
            raise _failed(self._model_name, "gave vectors it cannot use")
        # Scaled by the largest value first, so that a huge value cannot overflow
        # the norm and a tiny one cannot underflow it.
        scale = np.abs(rows).max(axis=1, keepdims=True)
        if not (scale > 0).all():
            raise _failed(self._model_name, "gave vectors it cannot use")
        scaled = rows / scale
        unit = (scaled / np.linalg.norm(scaled, axis=1, keepdims=True)).astype(
            np.float32
        )
        if not np.isfinite(unit).all():
            raise _failed(self._model_name, "gave vectors it cannot use")
        return cast(np.ndarray, unit)


def query_convention(prefix: str) -> str:
    """The text_convention of an embedder that adds `prefix` to a query."""
    return "raw" if not prefix else f"query prefix {json.dumps(prefix)}"
