"""An InferenceModel that runs a local chat model through llama.cpp.

This is one of the two modules that import llama_cpp, which it does only when a
model is loaded.
"""

import json
import os
import threading
from collections.abc import Mapping
from typing import Any, Protocol, cast

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import VerifiedModel
from agent_pfc.core.common.settings import ComputeSettings
from agent_pfc.core.runtime.compute import llama_options
from agent_pfc.core.runtime.context import require_loadable_context
from agent_pfc.core.runtime.errors import backend_failed as _failed
from agent_pfc.core.runtime.loading import accepting

# Of the context, a quarter is left for the answer, which is also the most the
# model may write; a fixed amount is left for the chat template around the input.
# That amount is an estimate, as each model has its own template: an input that
# passes the limit and still does not fit is refused when llama.cpp says so.
ANSWER_SHARE = 4
TEMPLATE_TOKENS = 64

_TOO_LONG = "the instructions and text are too long"
# What llama.cpp's ValueError says of a prompt that does not fit the context.
_OVERFLOW = "exceed context window"


def max_input_tokens(context_tokens: int) -> int:
    """The most tokens of instructions and text together that a context allows."""
    return context_tokens - context_tokens // ANSWER_SHARE - TEMPLATE_TOKENS


class _ChatModel(Protocol):
    """What of llama.cpp's Llama this module uses; tests pass a fake."""

    def create_chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        max_tokens: int,
        response_format: dict[str, Any],
    ) -> Any: ...

    def tokenize(self, text: bytes) -> list[int]: ...


class LlamaInferenceModel:
    """Answers an instruction about a text as a JSON object, one call at a time."""

    def __init__(
        self, model_name: str, model: _ChatModel, max_input_tokens: int
    ) -> None:
        provider, _, name = model_name.partition("/")
        if not provider.strip() or not name.strip():
            raise _invalid("model_name must be provider/model")
        if (
            not isinstance(max_input_tokens, int)
            or isinstance(max_input_tokens, bool)
            or max_input_tokens < 1
        ):
            raise _invalid("max_input_tokens must be a whole number, one or more")
        self._model_name = model_name
        self._model = model
        self._max_input_tokens = max_input_tokens
        # Tokens kept for the answer, which the model may not exceed.
        self._answer_tokens = max(1, max_input_tokens // (ANSWER_SHARE - 1))
        self._lock = threading.Lock()

    @classmethod
    def load(
        cls,
        model_name: str,
        file: VerifiedModel,
        context_tokens: int,
        compute: ComputeSettings,
    ) -> "LlamaInferenceModel":
        """Load the checked `file` for chat with a context of that size.

        Raises a backend_failed Failure naming the model, and no path or library
        text, when llama.cpp is missing or cannot load the file, or the file
        changed while it was loaded; an invalid_configuration Failure when the
        model was trained for fewer tokens than `context_tokens`; an invalid_input
        Failure when `compute` asks for more threads than the machine has cores.
        """
        try:
            # mypy may run where llama_cpp is not installed; it ships its own types.
            import llama_cpp  # type: ignore[import-not-found,unused-ignore]
        except (ImportError, OSError) as error:
            raise _failed(model_name, "llama.cpp is not available", error) from None
        try:
            require_loadable_context(
                llama_cpp, model_name, file.path, context_tokens
            )
            model = llama_cpp.Llama(
                model_path=str(file.path),
                n_ctx=context_tokens,
                verbose=False,
                **llama_options(model_name, compute, os.cpu_count()),
            )
        except (ValueError, RuntimeError, OSError) as error:
            raise _failed(model_name, "could not be loaded", error) from None
        with accepting(model_name, file, model):
            limit = max_input_tokens(context_tokens)
            return cls(model_name, cast(_ChatModel, model), limit)

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def max_input_tokens(self) -> int:
        return self._max_input_tokens

    def complete(
        self, instructions: str, text: str, answer_shape: Mapping[str, object]
    ) -> Mapping[str, object]:
        """The answer as a parsed JSON object, asked for under `answer_shape`."""
        _require_text("instructions", instructions)
        _require_text("text", text)
        if not isinstance(answer_shape, Mapping):
            raise _invalid("answer_shape must be an object")
        # Only this method raises a Failure from here on: whatever the model
        # raises or gives is replaced by one that repeats none of it.
        try:
            with self._lock:
                size = len(self._model.tokenize(instructions.encode())) + len(
                    self._model.tokenize(text.encode())
                )
        except Exception as error:
            raise _failed(self._model_name, "gave no answer", error) from None
        if size > self._max_input_tokens:
            raise _invalid(_TOO_LONG)
        try:
            with self._lock:
                response = self._model.create_chat_completion(
                    [
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": text},
                    ],
                    temperature=0.0,
                    max_tokens=self._answer_tokens,
                    response_format={
                        "type": "json_object",
                        "schema": dict(answer_shape),
                    },
                )
        except Exception as error:
            if isinstance(error, ValueError) and _OVERFLOW in str(error):
                raise _invalid(_TOO_LONG) from None
            raise _failed(self._model_name, "gave no answer", error) from None
        try:
            answer = json.loads(response["choices"][0]["message"]["content"])
        except Exception as error:
            failure = _failed(self._model_name, "gave no answer", error)
        else:
            if isinstance(answer, dict):
                return answer
            failure = _failed(self._model_name, "gave an answer that is no object")
        if _cut_short(response, self._answer_tokens):
            failure = _invalid(_TOO_LONG)
        raise failure from None


def _cut_short(response: Any, max_tokens: int) -> bool:
    """Whether the answer stopped before its own limit for want of room."""
    try:
        return bool(
            response["choices"][0]["finish_reason"] == "length"
            and response["usage"]["completion_tokens"] < max_tokens
        )
    except (KeyError, IndexError, TypeError):
        return False


def _require_text(name: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise _invalid(f"{name} is empty or whitespace only")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
