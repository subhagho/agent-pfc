"""The check of a context against what the model was trained for."""

from pathlib import PurePath
from types import SimpleNamespace

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.runtime.context import (
    require_loadable_context,
    require_trained_context,
    trained_context,
)

NAME = "huggingface/owner/model"


def _metadata(trained: object) -> dict[str, str]:
    return {"general.architecture": "qwen3", "qwen3.context_length": str(trained)}


def test_the_trained_context_is_read_from_the_architectures_key() -> None:
    assert trained_context(_metadata(32768)) == 32768
    # Another architecture's key is not used.
    other = {"general.architecture": "gemma4", "qwen3.context_length": "10"}
    assert trained_context(other) is None


@pytest.mark.parametrize(
    "metadata",
    [None, {}, [], "x", _metadata("x"), _metadata(0), _metadata(-5), _metadata("")],
)
def test_a_model_that_does_not_say_what_it_was_trained_for_is_taken_as_it_is(
    metadata: object,
) -> None:
    assert trained_context(metadata) is None
    require_trained_context(NAME, metadata, 10**9)


def test_a_context_beyond_the_trained_one_is_refused_naming_both() -> None:
    require_trained_context(NAME, _metadata(4096), 4096)
    with pytest.raises(Failure) as raised:
        require_trained_context(NAME, _metadata(4096), 4097)
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert NAME in raised.value.message
    assert "4096" in raised.value.message and "4097" in raised.value.message


@pytest.mark.parametrize("requested", [4096, 4097])
def test_the_probe_is_closed(requested: int) -> None:
    built: list[dict[str, object]] = []
    closed: list[bool] = []

    class Probe:
        metadata = _metadata(4096)

        def __init__(self, **options: object) -> None:
            built.append(options)

        def close(self) -> None:
            closed.append(True)

    library = SimpleNamespace(Llama=Probe)
    path = PurePath("model.gguf")
    if requested > 4096:
        with pytest.raises(Failure):
            require_loadable_context(library, NAME, path, requested)
    else:
        require_loadable_context(library, NAME, path, requested)
    assert [options["vocab_only"] for options in built] == [True]
    assert closed == [True]
