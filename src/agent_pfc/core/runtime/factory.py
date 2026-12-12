"""Building the two models of the settings, and refusing what is not supported.

Only local models run here. An external choice is refused before anything is
fetched or loaded, and no model is ever tried in place of a failed one.
"""

from agent_pfc.core.common.embedding import Embedder
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.inference import InferenceModel
from agent_pfc.core.common.models import ModelStore
from agent_pfc.core.common.settings import ModelChoice, ModelMode, Settings
from agent_pfc.core.runtime.llama_embedder import LlamaEmbedder
from agent_pfc.core.runtime.llama_inference import LlamaInferenceModel


def build_inference_model(settings: Settings, store: ModelStore) -> InferenceModel:
    """The inference model of `settings`, loaded from the file the store returns.

    Raises invalid_configuration, naming provider/model, for an external choice,
    saying whether send_history forbids it or no external provider is supported;
    the store's and the backend's Failures are raised as they are.
    """
    choice = settings.inference_model
    name = _name(choice)
    if choice.mode is ModelMode.EXTERNAL:
        if not settings.send_history:
            raise _refused(
                name, "is external and models.inference.send_history is false"
            )
        raise _refused(name, "is external and no external provider is supported yet")
    return LlamaInferenceModel.load(
        name,
        store.ensure(choice),
        settings.inference_context_tokens,
        settings.inference_compute,
    )


def build_embedder(settings: Settings, store: ModelStore) -> Embedder:
    """The embedder of `settings`, loaded from the file the store returns.

    Raises invalid_configuration, naming provider/model, for an external choice,
    whatever send_history is; the store's and the backend's Failures are raised
    as they are.
    """
    choice = settings.embedding_model
    name = _name(choice)
    if choice.mode is ModelMode.EXTERNAL:
        raise _refused(
            name, "is external and no external embedding provider is supported yet"
        )
    return LlamaEmbedder.load(
        name,
        store.ensure(choice),
        settings.embedding_context_tokens,
        settings.embedding_compute,
    )


def _name(choice: ModelChoice) -> str:
    return f"{choice.provider}/{choice.model}"


def _refused(name: str, why: str) -> Failure:
    return Failure(FailureKind.INVALID_CONFIGURATION, f"the model {name} {why}")
