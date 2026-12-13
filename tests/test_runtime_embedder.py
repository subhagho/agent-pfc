"""LlamaEmbedder against a fake model: no llama.cpp and no model file."""

import os
import sys
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from verified_files import verified

from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import ComputeSettings
from agent_pfc.core.runtime.llama_embedder import (
    QUERY_PREFIXES,
    LlamaEmbedder,
    query_convention,
)
from agent_pfc.core.utils.files import file_identity

NAME = "huggingface/owner/embed"
SECRET = "private-text"
DIMENSION = 4


def _fingerprint(convention: str = "raw") -> EncoderFingerprint:
    return EncoderFingerprint(
        model_name=NAME,
        backend_name="llama.cpp",
        backend_version="1",
        dimension=DIMENSION,
        text_convention=convention,
        dtype="float32",
        model_digest="digest",
    )


class FakeModel:
    """Gives a vector that depends on its text, or what it is told to."""

    def __init__(self, rows: Callable[[list[str]], Any] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.truncates: list[bool] = []
        self._rows = rows or self._default

    @staticmethod
    def _default(texts: list[str]) -> list[list[float]]:
        return [
            [float(len(text)), 1.0 + index, float(ord(text[0])), 2.0]
            for index, text in enumerate(texts)
        ]

    def tokenize(self, text: bytes) -> list[int]:
        """A word is a token."""
        return list(range(len(text.split())))

    def embed(self, input: list[str], *, truncate: bool) -> Any:
        self.truncates.append(truncate)
        self.calls.append(list(input))
        return self._rows(input)


def _embedder(
    model: FakeModel, prefix: str = "", max_tokens: int = 1000
) -> LlamaEmbedder:
    return LlamaEmbedder(
        NAME, model, _fingerprint(query_convention(prefix)), prefix, max_tokens
    )


def test_llama_embedder_returns_one_unit_row_per_text_in_order() -> None:
    model = FakeModel()
    embedder = _embedder(model)
    texts = ["alpha", "bb", "c"]
    rows = embedder.encode(texts)
    assert rows.shape == (3, DIMENSION)
    assert rows.dtype == np.float32
    assert np.allclose(np.linalg.norm(rows, axis=1), 1.0, atol=1e-6)
    expected = np.asarray(FakeModel._default(texts), dtype=np.float64)
    expected = expected / np.linalg.norm(expected, axis=1, keepdims=True)
    assert np.allclose(rows, expected, atol=1e-6)
    # One row of another text does not change the row of this one.
    single = embedder.encode(["alpha"])
    assert single.shape == (1, DIMENSION)
    assert model.calls == [texts, ["alpha"]]


@pytest.mark.parametrize("size", [1e308, 1e-320, 3e38, 1e-40])
def test_a_row_of_extreme_but_finite_values_is_still_a_unit_row(size: float) -> None:
    embedder = _embedder(FakeModel(lambda texts: [[size, size, 0.0, 0.0]] * len(texts)))
    rows = embedder.encode(["text"])
    assert np.isfinite(rows).all()
    assert np.allclose(np.linalg.norm(rows, axis=1), 1.0, atol=1e-6)


def test_no_texts_give_no_rows_and_the_model_is_not_called() -> None:
    model = FakeModel()
    embedder = _embedder(model)
    for method in (embedder.encode, embedder.encode_query):
        rows = method([])
        assert rows.shape == (0, DIMENSION)
        assert rows.dtype == np.float32
    assert model.calls == []


@pytest.mark.parametrize("blank", ["", "   ", "\n\t"])
def test_a_blank_text_is_invalid_input_naming_its_position_before_the_model_is_called(
    blank: str,
) -> None:
    model = FakeModel()
    embedder = _embedder(model)
    for method in (embedder.encode, embedder.encode_query):
        with pytest.raises(Failure) as raised:
            method([SECRET, blank])
        assert raised.value.kind is FailureKind.INVALID_INPUT
        assert "text 1" in raised.value.message
        assert SECRET not in raised.value.message
    assert model.calls == []


def test_encode_query_adds_the_prefix_and_the_fingerprint_names_it() -> None:
    model = FakeModel()
    embedder = _embedder(model, prefix="Query: ")
    embedder.encode(["text"])
    embedder.encode_query(["text"])
    assert model.calls == [["text"], ["Query: text"]]
    assert "Query: " in embedder.fingerprint.text_convention
    # Another prefix gives another fingerprint, and the two cannot be mixed up.
    other = _embedder(FakeModel(), prefix="Other: ").fingerprint
    assert other != embedder.fingerprint
    with pytest.raises(Failure) as raised:
        LlamaEmbedder(NAME, FakeModel(), embedder.fingerprint, "Other: ", 10)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    with pytest.raises(Failure):
        LlamaEmbedder(NAME, FakeModel(), _fingerprint("raw"), "Query: ", 10)


def test_a_model_without_a_prefix_gives_the_same_row_for_a_query() -> None:
    embedder = _embedder(FakeModel())
    assert np.array_equal(embedder.encode(["text"]), embedder.encode_query(["text"]))
    assert embedder.fingerprint.text_convention == "raw"


@pytest.mark.parametrize(
    "rows",
    [
        lambda texts: [[1.0, 0.0, 0.0] for _ in texts],  # wrong size
        lambda texts: [[1.0, 0.0, 0.0, float("nan")] for _ in texts],
        lambda texts: [[1.0, 0.0, 0.0, float("inf")] for _ in texts],
        lambda texts: [[0.0, 0.0, 0.0, 0.0] for _ in texts],  # zero norm
        lambda texts: [[1.0, 0.0, 0.0, 0.0]],  # too few rows
        lambda texts: [[1.0, 0.0, 0.0, 0.0], [1.0, 0.0]],  # ragged
        lambda texts: [[[1.0, 0.0, 0.0, 0.0]] for _ in texts],  # one row per token
        lambda texts: [["a", "b", "c", "d"] for _ in texts],
        lambda texts: [[10**400, 0, 0, 0] for _ in texts],  # too large for a float
        lambda texts: (_ for _ in ()).throw(RuntimeError(SECRET)),
    ],
)
def test_a_model_error_or_a_bad_row_gives_backend_failed_and_no_rows(
    rows: Callable[[list[str]], Any],
) -> None:
    embedder = _embedder(FakeModel(rows))
    # The first text would have a good row; none of them is returned.
    with pytest.raises(Failure) as raised:
        embedder.encode(["one", "two"])
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert NAME in raised.value.message
    assert SECRET not in raised.value.message
    assert raised.value.__cause__ is None


def test_two_threads_reach_the_model_one_at_a_time() -> None:
    active = 0
    overlapped = False
    guard = threading.Lock()

    def rows(texts: list[str]) -> list[list[float]]:
        nonlocal active, overlapped
        with guard:
            active += 1
            overlapped = overlapped or active > 1
        time.sleep(0.05)
        with guard:
            active -= 1
        return FakeModel._default(texts)

    embedder = _embedder(FakeModel(rows))
    threads = [
        threading.Thread(target=embedder.encode, args=(["text"],)) for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not overlapped


def test_the_profile_table_gives_qwen3_its_prefix_and_an_unlisted_model_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    qwen = "huggingface/Qwen/Qwen3-Embedding-0.6B-GGUF"
    assert QUERY_PREFIXES[qwen].startswith("Instruct: ")
    assert QUERY_PREFIXES[qwen].endswith("\nQuery: ")
    assert NAME not in QUERY_PREFIXES
    _install_fake_llama(monkeypatch, size=DIMENSION)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"model bytes")
    listed = LlamaEmbedder.load(qwen, verified(file), 2048, ComputeSettings())
    unlisted = LlamaEmbedder.load(NAME, verified(file), 2048, ComputeSettings())
    assert "Instruct: Given a short description" in listed.fingerprint.text_convention
    assert unlisted.fingerprint.text_convention == "raw"
    assert listed.fingerprint != unlisted.fingerprint


def _install_fake_llama(
    monkeypatch: pytest.MonkeyPatch,
    size: object = DIMENSION,
    load_error: Exception | None = None,
    trained: object = 32768,
    during_load: Callable[[], object] | None = None,
    closed: list[str] | None = None,
) -> list[dict[str, Any]]:
    """A llama_cpp module whose Llama records how it was loaded and closed."""
    loads: list[dict[str, Any]] = []

    class Llama:
        def __init__(self, **options: Any) -> None:
            if load_error is not None:
                raise load_error
            # A look at the file's header is not a load of the model.
            self._kind = "probe" if options.get("vocab_only") else "model"
            if self._kind == "model":
                loads.append(options)
                if during_load is not None:
                    during_load()

        def close(self) -> None:
            if closed is not None:
                closed.append(self._kind)

        def n_embd(self) -> object:
            return size

        metadata = (
            {}
            if trained is None
            else {"general.architecture": "a", "a.context_length": str(trained)}
        )

        def tokenize(self, text: bytes) -> list[int]:
            return list(range(len(text.split())))

        def embed(self, input: Sequence[str], **options: Any) -> list[list[float]]:
            return FakeModel._default(list(input))

    module = ModuleType("llama_cpp")
    module.Llama = Llama  # type: ignore[attr-defined]
    module.__version__ = "9.9.9"  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "llama_cpp", module)
    return loads


def test_load_gives_a_fingerprint_of_the_file_and_loads_it_for_embedding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loads = _install_fake_llama(monkeypatch, size=DIMENSION)
    monkeypatch.setattr(os, "cpu_count", lambda: 12)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"model bytes")
    checked = verified(file, "ab" * 32)
    embedder = LlamaEmbedder.load(NAME, checked, 1024, ComputeSettings())
    fingerprint = embedder.fingerprint
    assert fingerprint.model_name == NAME
    assert fingerprint.backend_name == "llama.cpp"
    assert fingerprint.backend_version == "9.9.9"
    assert fingerprint.dimension == DIMENSION
    assert fingerprint.model_digest == "ab" * 32
    # A text is cut at the batch size, so the batch is as large as the context.
    assert loads == [
        {
            "model_path": str(file),
            "embedding": True,
            "n_ctx": 1024,
            "n_batch": 1024,
            "n_ubatch": 1024,
            "verbose": False,
            "n_threads": 6,
            "n_threads_batch": 6,
            "n_gpu_layers": -1,
        }
    ]
    assert embedder.encode(["text"]).shape == (1, DIMENSION)


@pytest.mark.parametrize("size", [None, 0, -3, True, "4", 2.5])
def test_load_turns_no_embedding_size_into_backend_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, size: object
) -> None:
    closed: list[str] = []
    _install_fake_llama(monkeypatch, size=size, closed=closed)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"x")
    with pytest.raises(Failure) as raised:
        LlamaEmbedder.load(NAME, verified(file), 1024, ComputeSettings())
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert NAME in raised.value.message
    assert str(tmp_path) not in raised.value.message
    assert closed.count("model") == 1


def rewritten(file: Path) -> None:
    file.write_bytes(b"other model bytes")


@pytest.mark.parametrize("change", [rewritten, Path.unlink])
def test_a_file_changed_during_the_load_is_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: Callable[[Path], None],
) -> None:
    file = tmp_path / "model.gguf"
    file.write_bytes(b"model bytes")
    checked = verified(file)
    closed: list[str] = []
    _install_fake_llama(monkeypatch, during_load=lambda: change(file), closed=closed)
    with pytest.raises(Failure) as raised:
        LlamaEmbedder.load(NAME, checked, 1024, ComputeSettings())
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.message == f"{NAME} has a file that changed while it was loaded"
    assert raised.value.__cause__ is None
    assert closed.count("model") == 1


def test_an_accepted_model_is_not_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    closed: list[str] = []
    _install_fake_llama(monkeypatch, closed=closed)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"x")
    LlamaEmbedder.load(NAME, verified(file), 1024, ComputeSettings())
    assert "model" not in closed


def test_the_digest_is_the_stores_and_the_file_is_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_fake_llama(monkeypatch)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"model bytes")
    # Not the digest of these bytes, so that it can only have been handed over.
    checked = verified(file, "cd" * 32)

    def refused(*_: object, **__: object) -> None:
        raise AssertionError("the model file was opened")

    with monkeypatch.context() as patched:
        patched.setattr("builtins.open", refused)
        patched.setattr(Path, "open", refused)
        embedder = LlamaEmbedder.load(NAME, checked, 1024, ComputeSettings())
    assert embedder.fingerprint.model_digest == "cd" * 32
    assert file_identity(file) == checked.identity


@pytest.mark.parametrize("error", [ValueError, RuntimeError, OSError])
def test_load_turns_a_file_llama_cpp_cannot_load_into_backend_failed_without_a_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: type[Exception]
) -> None:
    _install_fake_llama(monkeypatch, load_error=error(f"bad {tmp_path}"))
    file = tmp_path / "model.gguf"
    file.write_bytes(b"x")
    with pytest.raises(Failure) as raised:
        LlamaEmbedder.load(NAME, verified(file), 1024, ComputeSettings())
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert NAME in raised.value.message
    assert str(tmp_path) not in raised.value.message
    assert raised.value.__cause__ is None


@pytest.mark.parametrize("error", [ImportError, OSError])
def test_load_turns_a_missing_llama_cpp_into_backend_failed_without_a_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: type[Exception]
) -> None:
    class Missing:
        def find_spec(self, *_: object) -> None:
            raise error(f"no library at {tmp_path}")

    monkeypatch.delitem(sys.modules, "llama_cpp", raising=False)
    monkeypatch.setattr(sys, "meta_path", [Missing(), *sys.meta_path])
    file = tmp_path / "model.gguf"
    file.write_bytes(b"x")
    with pytest.raises(Failure) as raised:
        LlamaEmbedder.load(NAME, verified(file), 1024, ComputeSettings())
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert "not available" in raised.value.message
    assert str(tmp_path) not in raised.value.message


def test_load_turns_an_unreadable_file_into_backend_failed_without_a_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_fake_llama(monkeypatch)
    with pytest.raises(Failure) as raised:
        missing = verified(tmp_path / "missing.gguf")
        LlamaEmbedder.load(NAME, missing, 1024, ComputeSettings())
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert str(tmp_path) not in raised.value.message


def test_load_refuses_a_context_beyond_what_the_model_was_trained_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loads = _install_fake_llama(monkeypatch, trained=2048)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"x")
    fits = LlamaEmbedder.load(NAME, verified(file), 2048, ComputeSettings())
    assert fits.fingerprint.dimension == DIMENSION
    assert len(loads) == 1
    with pytest.raises(Failure) as raised:
        LlamaEmbedder.load(NAME, verified(file), 4096, ComputeSettings())
    # Refused from the file's header: nothing was allocated for 4096.
    assert len(loads) == 1
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert NAME in raised.value.message
    assert "2048" in raised.value.message and "4096" in raised.value.message
    assert str(tmp_path) not in raised.value.message


@pytest.mark.parametrize("trained", [None, 0, -1, "x"])
def test_load_goes_on_when_the_model_does_not_state_its_trained_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, trained: object
) -> None:
    _install_fake_llama(monkeypatch, trained=trained)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"x")
    embedder = LlamaEmbedder.load(NAME, verified(file), 4096, ComputeSettings())
    assert embedder.encode(["a"]).shape == (1, DIMENSION)


@pytest.mark.parametrize("method", ["encode", "encode_query"])
def test_a_text_over_the_limit_is_refused_not_cut_short(method: str) -> None:
    model = FakeModel()
    embedder = _embedder(model, prefix="Query: ", max_tokens=5)
    call = getattr(embedder, method)
    # The prefix is a token too: "Query: " is one word.
    fits = "one two three four" if method == "encode_query" else "a b c d e"
    assert call([fits]).shape == (1, DIMENSION)
    calls = len(model.calls)
    over = f"{SECRET} " * 6
    with pytest.raises(Failure) as raised:
        call([fits, over])
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert "text 1" in raised.value.message and "5 tokens" in raised.value.message
    assert SECRET not in raised.value.message
    # The model was not asked, so no row was made of any of them.
    assert len(model.calls) == calls


def test_the_model_is_told_not_to_cut_a_text_short() -> None:
    model = FakeModel()
    _embedder(model).encode(["one two"])
    assert model.truncates == [False]


def test_a_limit_that_is_not_a_whole_number_is_refused() -> None:
    for bad in (0, -1, True, 2.5, "3", None):
        with pytest.raises(Failure) as raised:
            _embedder(FakeModel(), max_tokens=bad)  # type: ignore[arg-type]
        assert raised.value.kind is FailureKind.INVALID_INPUT


def test_a_tokenizer_error_gives_backend_failed_without_its_text() -> None:
    class Broken(FakeModel):
        def tokenize(self, text: bytes) -> list[int]:
            raise RuntimeError(SECRET)

    with pytest.raises(Failure) as raised:
        _embedder(Broken()).encode(["text"])
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert SECRET not in raised.value.message
    assert raised.value.__cause__ is None


def test_the_class_of_a_backend_error_is_logged_and_its_text_is_not(
    caplog: pytest.LogCaptureFixture,
) -> None:
    class Broken(FakeModel):
        def embed(self, input: list[str], *, truncate: bool) -> Any:
            raise RuntimeError(SECRET)

    with caplog.at_level("DEBUG", logger="agent_pfc.core.runtime.errors"):
        with pytest.raises(Failure):
            _embedder(Broken()).encode(["text"])
    assert "RuntimeError" in caplog.text and NAME in caplog.text
    assert SECRET not in caplog.text


@pytest.mark.parametrize(
    ("compute", "threads", "layers"),
    [(ComputeSettings(), 4, -1), (ComputeSettings(threads=3, gpu_layers=0), 3, 0)],
)
def test_the_options_passed_to_llama_cpp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    compute: ComputeSettings,
    threads: int,
    layers: int,
) -> None:
    loads = _install_fake_llama(monkeypatch)
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"x")
    LlamaEmbedder.load(NAME, verified(file), 1024, compute)
    assert [
        (load["n_threads"], load["n_threads_batch"], load["n_gpu_layers"])
        for load in loads
    ] == [(threads, threads, layers)]


def test_more_threads_than_cores_load_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loads = _install_fake_llama(monkeypatch)
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    file = tmp_path / "model.gguf"
    file.write_bytes(b"x")
    with pytest.raises(Failure) as raised:
        LlamaEmbedder.load(NAME, verified(file), 1024, ComputeSettings(threads=9))
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message.startswith(f"{NAME}: threads must be at most 8")
    assert loads == []
