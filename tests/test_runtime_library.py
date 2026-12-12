"""What the backends ask of llama.cpp, held to the installed llama_cpp.

The other runtime tests stand a module of their own in for llama_cpp, which takes
whatever it is given. Here the backends run against such a stand-in that records
every call, and each call is then held to the installed library: no model and no
model file is needed.
"""

import inspect
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from verified_files import verified

from agent_pfc.core.common.settings import ComputeSettings
from agent_pfc.core.runtime import llama_inference
from agent_pfc.core.runtime.llama_embedder import LlamaEmbedder
from agent_pfc.core.runtime.llama_inference import LlamaInferenceModel

try:
    import llama_cpp  # type: ignore[import-not-found,unused-ignore]
except (ImportError, OSError, RuntimeError) as error:
    pytest.skip(
        f"llama_cpp cannot be imported: {type(error).__name__}",
        allow_module_level=True,
    )

# A method name, and the positional and named arguments it was called with.
Call = tuple[str, tuple[Any, ...], dict[str, Any]]


def _recorded(monkeypatch: pytest.MonkeyPatch, folder: Path) -> list[Call]:
    """Every call the loaders and what they load make of llama_cpp's Llama."""
    calls: list[Call] = []

    class Llama:
        metadata: Mapping[str, str] = {}

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            calls.append(("__init__", args, kwargs))

        def close(self, *args: Any, **kwargs: Any) -> None:
            calls.append(("close", args, kwargs))

        def n_embd(self, *args: Any, **kwargs: Any) -> int:
            calls.append(("n_embd", args, kwargs))
            return 4

        def tokenize(self, *args: Any, **kwargs: Any) -> list[int]:
            calls.append(("tokenize", args, kwargs))
            return [1]

        def embed(self, *args: Any, **kwargs: Any) -> list[list[float]]:
            calls.append(("embed", args, kwargs))
            return [[1.0] * 4]

        def create_chat_completion(self, *args: Any, **kwargs: Any) -> Any:
            calls.append(("create_chat_completion", args, kwargs))
            return {"choices": [{"message": {"content": json.dumps({})}}]}

    stand_in = ModuleType("llama_cpp")
    stand_in.__dict__.update(Llama=Llama, __version__="0")
    file = folder / "model.gguf"
    file.write_bytes(b"x")
    compute = ComputeSettings()
    with monkeypatch.context() as patched:
        patched.setitem(sys.modules, "llama_cpp", stand_in)
        embedder = LlamaEmbedder.load("p/embed", verified(file), 512, compute)
        embedder.encode(["a"])
        model = LlamaInferenceModel.load("p/chat", verified(file), 512, compute)
        model.complete("Count.", "a", {"type": "object"})
    return calls


def _require_named(calls: list[Call]) -> None:
    """Each call fits the installed method, by parameters that method names."""
    catch_alls = (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
    for method, args, kwargs in calls:
        signature = inspect.signature(getattr(llama_cpp.Llama, method))
        named = {
            name
            for name, parameter in signature.parameters.items()
            if parameter.kind not in catch_alls
        }
        unnamed = sorted(set(kwargs) - named)
        # Llama.__init__ takes any name, so binding alone would not show these.
        assert not unnamed, f"Llama.{method} does not name {unnamed}"
        signature.bind(object(), *args, **kwargs)


def test_the_calls_match_the_installed_llama_cpp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _recorded(monkeypatch, tmp_path)
    assert {method for method, _, _ in calls} == {
        "__init__",
        "close",
        "n_embd",
        "tokenize",
        "embed",
        "create_chat_completion",
    }
    _require_named(calls)

    # What is read of an answer is in the library's declared response types.
    types = llama_cpp.llama_types
    response = types.CreateChatCompletionResponse.__annotations__
    assert {"choices", "usage"} <= set(response)
    choice = types.ChatCompletionResponseChoice.__annotations__
    assert {"message", "finish_reason"} <= set(choice)
    assert "content" in types.ChatCompletionResponseMessage.__annotations__
    assert "completion_tokens" in types.CompletionUsage.__annotations__

    # The overflow that is looked for is what the library raises.
    overflow = re.escape(llama_inference._OVERFLOW)
    assert re.search(
        rf'raise ValueError\(\s*f"[^"\n]*{overflow}',
        inspect.getsource(llama_cpp.llama),
    )


def test_an_argument_the_installed_library_does_not_name_is_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        llama_inference, "llama_options", lambda *_: {"n_gpu_layer": -1}
    )
    calls = _recorded(monkeypatch, tmp_path)
    with pytest.raises(AssertionError, match="n_gpu_layer"):
        _require_named(calls)
