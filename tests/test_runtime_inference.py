"""LlamaInferenceModel against a fake chat model: no llama.cpp and no model file."""

import json
import os
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from verified_files import verified

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import ComputeSettings
from agent_pfc.core.runtime.llama_inference import LlamaInferenceModel, max_input_tokens

NAME = "huggingface/owner/chat"
SECRET = "private-text"
SHAPE: dict[str, object] = {
    "type": "object",
    "properties": {"count": {"type": "integer"}},
}


def _reply(content: object) -> dict[str, Any]:
    return {"choices": [{"message": {"content": content}}]}


class FakeChat:
    """Answers with a given reply; counts a word as a token."""

    def __init__(self, reply: Callable[[], Any] | None = None) -> None:
        self.requests: list[dict[str, Any]] = []
        self._reply = reply or (lambda: _reply(json.dumps({"count": 2})))

    def tokenize(self, text: bytes) -> list[int]:
        return list(range(len(text.split())))

    def create_chat_completion(
        self, messages: list[dict[str, str]], **options: Any
    ) -> Any:
        self.requests.append({"messages": messages, **options})
        return self._reply()


def _model(chat: FakeChat, limit: int = 100) -> LlamaInferenceModel:
    return LlamaInferenceModel(NAME, chat, limit)


def test_llama_inference_model_returns_the_parsed_object_under_the_answer_shape() -> (
    None
):
    chat = FakeChat()
    answer = _model(chat).complete("Count the items.", "one two", SHAPE)
    assert answer == {"count": 2}
    (request,) = chat.requests
    # Instructions and text are separate messages; the shape is the schema.
    assert request["messages"] == [
        {"role": "system", "content": "Count the items."},
        {"role": "user", "content": "one two"},
    ]
    assert request["temperature"] == 0.0
    assert request["response_format"] == {"type": "json_object", "schema": SHAPE}
    assert request["max_tokens"] >= 1


@pytest.mark.parametrize(("instructions", "text"), [("", "t"), ("i", " \n"), (" ", "")])
def test_blank_input_is_invalid_input_without_repeating_it_or_calling_the_model(
    instructions: str, text: str
) -> None:
    chat = FakeChat()
    with pytest.raises(Failure) as raised:
        _model(chat).complete(instructions, text, SHAPE)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert chat.requests == []


def test_input_over_the_limit_is_invalid_input_without_repeating_it() -> None:
    chat = FakeChat()
    model = _model(chat, limit=5)
    # Exactly the limit is accepted.
    model.complete("a b", "c d e", SHAPE)
    with pytest.raises(Failure) as raised:
        model.complete(f"{SECRET} a b", "c d e", SHAPE)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert SECRET not in raised.value.message
    assert len(chat.requests) == 1


def _raise() -> Any:
    raise RuntimeError(SECRET)


@pytest.mark.parametrize(
    "reply",
    [
        _raise,
        lambda: _reply(f"not json {SECRET}"),
        lambda: _reply(json.dumps([SECRET])),
        lambda: _reply(json.dumps(SECRET)),
        lambda: _reply("null"),
        lambda: _reply(None),
        lambda: {"choices": []},
        lambda: {},
        lambda: None,
        lambda: _reply('{"count": '),
    ],
)
def test_a_model_error_or_a_bad_answer_gives_backend_failed_without_the_answer(
    reply: Callable[[], Any],
) -> None:
    with pytest.raises(Failure) as raised:
        _model(FakeChat(reply)).complete("Count.", "text", SHAPE)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert NAME in raised.value.message
    assert SECRET not in raised.value.message
    assert raised.value.__cause__ is None


def _ended(
    content: str, tokens: int, reason: str = "length"
) -> Callable[[], dict[str, Any]]:
    """A reply that says why the model stopped and how much it had written."""
    return lambda: {
        "choices": [{"message": {"content": content}, "finish_reason": reason}],
        "usage": {"completion_tokens": tokens},
    }


def _refuse(error: Exception) -> Callable[[], Any]:
    def reply() -> Any:
        raise error

    return reply


_OVERFLOW = f"Requested tokens (9000) exceed context window of 8192 {SECRET}"
# For a limit of 100 input tokens, the most the model is asked to write.
_ASKED = 33


@pytest.mark.parametrize(
    "reply",
    [
        _refuse(ValueError(_OVERFLOW)),
        _ended(f'{{"count": "{SECRET}', _ASKED - 1),
        _ended(json.dumps([SECRET]), 1),
        _ended("", 0),
    ],
)
def test_a_context_overflow_is_invalid_input(reply: Callable[[], Any]) -> None:
    chat = FakeChat(reply)
    with pytest.raises(Failure) as raised:
        _model(chat).complete("Count.", "text", SHAPE)
    assert chat.requests[0]["max_tokens"] == _ASKED
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message == "the instructions and text are too long"
    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__


@pytest.mark.parametrize(
    "reply",
    [
        _ended('{"count": ', _ASKED),
        _ended('{"count": ', _ASKED + 1),
        _ended('{"count": ', 5, reason="stop"),
        _ended("3", _ASKED),
        _refuse(ValueError(SECRET)),
        _refuse(RuntimeError(_OVERFLOW)),
        lambda: {"choices": [{"message": {"content": "{"}, "finish_reason": "length"}]},
    ],
)
def test_other_errors_and_an_answer_at_its_own_limit_stay_backend_failed(
    reply: Callable[[], Any],
) -> None:
    with pytest.raises(Failure) as raised:
        _model(FakeChat(reply)).complete("Count.", "text", SHAPE)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert SECRET not in raised.value.message
    assert raised.value.__cause__ is None


def test_a_whole_object_is_returned_however_the_model_stopped() -> None:
    chat = FakeChat(_ended('{"count": 2}', 1))
    assert _model(chat).complete("Count.", "text", SHAPE) == {"count": 2}


@pytest.mark.parametrize(
    "error", [RuntimeError(SECRET), Failure(FailureKind.INVALID_INPUT, SECRET)]
)
def test_a_tokenizer_error_gives_backend_failed(error: Exception) -> None:
    chat = FakeChat()

    def broken(text: bytes) -> list[int]:
        raise error

    chat.tokenize = broken  # type: ignore[method-assign]
    with pytest.raises(Failure) as raised:
        _model(chat).complete("Count.", "text", SHAPE)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert SECRET not in raised.value.message


def test_a_failure_raised_by_the_model_is_replaced_not_passed_on() -> None:
    def reply() -> Any:
        raise Failure(FailureKind.INVALID_INPUT, SECRET)

    with pytest.raises(Failure) as raised:
        _model(FakeChat(reply)).complete("Count.", "text", SHAPE)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert NAME in raised.value.message
    assert SECRET not in raised.value.message
    assert raised.value.__cause__ is None


def test_model_name_is_provider_and_model() -> None:
    assert _model(FakeChat()).model_name == NAME
    for bad in ("chat", "/chat", "provider/", " / "):
        with pytest.raises(Failure):
            LlamaInferenceModel(bad, FakeChat(), 10)
    with pytest.raises(Failure):
        LlamaInferenceModel(NAME, FakeChat(), 0)


def test_calls_reach_the_model_one_at_a_time() -> None:
    active = 0
    overlapped = False
    guard = threading.Lock()

    def reply() -> dict[str, Any]:
        nonlocal active, overlapped
        with guard:
            active += 1
            overlapped = overlapped or active > 1
        time.sleep(0.05)
        with guard:
            active -= 1
        return _reply("{}")

    model = _model(FakeChat(reply))
    threads = [
        threading.Thread(target=model.complete, args=("Do.", "text", SHAPE))
        for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not overlapped


def _install_fake_llama(
    monkeypatch: pytest.MonkeyPatch,
    load_error: Exception | None = None,
    trained: object = 131072,
    during_load: Callable[[], object] | None = None,
    closed: list[str] | None = None,
) -> list[dict[str, Any]]:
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

        metadata = (
            {}
            if trained is None
            else {"general.architecture": "a", "a.context_length": str(trained)}
        )

        def tokenize(self, text: bytes) -> list[int]:
            return list(range(len(text.split())))

        def create_chat_completion(self, messages: object, **options: Any) -> Any:
            return _reply("{}")

    module = ModuleType("llama_cpp")
    module.Llama = Llama  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "llama_cpp", module)
    return loads


@pytest.mark.parametrize("context", [512, 4096, 8192])
def test_load_sets_max_input_tokens_from_the_context_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, context: int
) -> None:
    loads = _install_fake_llama(monkeypatch)
    monkeypatch.setattr(os, "cpu_count", lambda: 12)
    file = tmp_path / "chat.gguf"
    file.write_bytes(b"x")
    model = LlamaInferenceModel.load(NAME, verified(file), context, ComputeSettings())
    assert loads == [
        {
            "model_path": str(file),
            "n_ctx": context,
            "verbose": False,
            "n_threads": 6,
            "n_threads_batch": 6,
            "n_gpu_layers": -1,
        }
    ]
    assert model.max_input_tokens == max_input_tokens(context)
    # Room is left for the answer and the template.
    assert 0 < model.max_input_tokens < context
    assert context - model.max_input_tokens >= context // 4
    assert model.complete("Do.", "text", SHAPE) == {}


def rewritten(file: Path) -> None:
    file.write_bytes(b"other model bytes")


@pytest.mark.parametrize("change", [rewritten, Path.unlink])
def test_a_file_changed_during_the_load_is_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: Callable[[Path], None],
) -> None:
    file = tmp_path / "chat.gguf"
    file.write_bytes(b"model bytes")
    checked = verified(file)
    closed: list[str] = []
    _install_fake_llama(monkeypatch, during_load=lambda: change(file), closed=closed)
    with pytest.raises(Failure) as raised:
        LlamaInferenceModel.load(NAME, checked, 4096, ComputeSettings())
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.message == f"{NAME} has a file that changed while it was loaded"
    assert raised.value.__cause__ is None
    assert closed.count("model") == 1


def test_a_model_refused_after_it_was_loaded_is_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    closed: list[str] = []
    _install_fake_llama(monkeypatch, closed=closed)
    file = tmp_path / "chat.gguf"
    file.write_bytes(b"x")
    LlamaInferenceModel.load(NAME, verified(file), 4096, ComputeSettings())
    assert "model" not in closed
    with pytest.raises(Failure):
        LlamaInferenceModel.load("no-provider", verified(file), 4096, ComputeSettings())
    assert closed.count("model") == 1


@pytest.mark.parametrize("error", [ValueError, RuntimeError, OSError])
def test_load_turns_a_file_llama_cpp_cannot_load_into_backend_failed_without_a_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: type[Exception]
) -> None:
    _install_fake_llama(monkeypatch, error(f"bad {tmp_path}"))
    with pytest.raises(Failure) as raised:
        file = verified(tmp_path / "chat.gguf")
        LlamaInferenceModel.load(NAME, file, 4096, ComputeSettings())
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
    with pytest.raises(Failure) as raised:
        file = verified(tmp_path / "chat.gguf")
        LlamaInferenceModel.load(NAME, file, 4096, ComputeSettings())
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert "not available" in raised.value.message
    assert str(tmp_path) not in raised.value.message


def test_load_refuses_a_context_beyond_what_the_model_was_trained_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loads = _install_fake_llama(monkeypatch, trained=4096)
    file = tmp_path / "chat.gguf"
    file.write_bytes(b"x")
    model = LlamaInferenceModel.load(NAME, verified(file), 4096, ComputeSettings())
    assert model.max_input_tokens > 0
    assert len(loads) == 1
    with pytest.raises(Failure) as raised:
        LlamaInferenceModel.load(NAME, verified(file), 8192, ComputeSettings())
    # Refused from the file's header: nothing was allocated for 8192.
    assert len(loads) == 1
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert NAME in raised.value.message
    assert "4096" in raised.value.message and "8192" in raised.value.message
    assert str(tmp_path) not in raised.value.message


@pytest.mark.parametrize("trained", [None, 0, -1, "x"])
def test_load_goes_on_when_the_model_does_not_state_its_trained_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, trained: object
) -> None:
    _install_fake_llama(monkeypatch, trained=trained)
    file = tmp_path / "chat.gguf"
    file.write_bytes(b"x")
    model = LlamaInferenceModel.load(NAME, verified(file), 4096, ComputeSettings())
    assert model.max_input_tokens > 0


def test_the_class_of_a_backend_error_is_logged_and_its_text_is_not(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken() -> Any:
        raise RuntimeError(SECRET)

    with caplog.at_level("DEBUG", logger="agent_pfc.core.runtime.errors"):
        with pytest.raises(Failure):
            _model(FakeChat(broken)).complete("Do.", "text", SHAPE)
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
    file = tmp_path / "chat.gguf"
    file.write_bytes(b"x")
    LlamaInferenceModel.load(NAME, verified(file), 4096, compute)
    assert [
        (load["n_threads"], load["n_threads_batch"], load["n_gpu_layers"])
        for load in loads
    ] == [(threads, threads, layers)]


def test_more_threads_than_cores_load_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loads = _install_fake_llama(monkeypatch)
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    file = tmp_path / "chat.gguf"
    file.write_bytes(b"x")
    with pytest.raises(Failure) as raised:
        LlamaInferenceModel.load(NAME, verified(file), 4096, ComputeSettings(threads=9))
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message.startswith(f"{NAME}: threads must be at most 8")
    assert loads == []
