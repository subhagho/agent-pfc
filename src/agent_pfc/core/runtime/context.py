"""Checking the context a model is loaded for against the one it was made for."""

from collections.abc import Mapping
from pathlib import PurePath
from typing import Any

from agent_pfc.core.common.failures import Failure, FailureKind


def trained_context(metadata: object) -> int | None:
    """The tokens a model was trained for, from its file's metadata, if it says."""
    if not isinstance(metadata, Mapping):
        return None
    value = metadata.get(f"{metadata.get('general.architecture')}.context_length")
    try:
        trained = int(str(value))
    except ValueError:
        return None
    return trained if trained > 0 else None


def require_trained_context(
    model_name: str, metadata: object, requested: int
) -> None:
    """Raise invalid_configuration when `requested` exceeds what the model was
    trained for; a model that does not say is taken as it is."""
    trained = trained_context(metadata)
    if trained is not None and requested > trained:
        raise Failure(
            FailureKind.INVALID_CONFIGURATION,
            f"{model_name} was trained for {trained} tokens and is not loaded "
            f"for {requested}",
        )


def require_loadable_context(
    llama_cpp: Any, model_name: str, path: PurePath, requested: int
) -> None:
    """Refuse `requested` tokens, before the model is loaded for them, when the file
    says it was trained for fewer.

    Only the file's header is read, because loading a model for a huge context
    allocates its memory first. `llama_cpp` is the library, passed in so that only
    the backend modules import it. Its errors are for the caller to turn.
    """
    probe = llama_cpp.Llama(model_path=str(path), vocab_only=True, verbose=False)
    try:
        require_trained_context(model_name, probe.metadata, requested)
    finally:
        probe.close()
