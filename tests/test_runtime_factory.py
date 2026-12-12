"""The factories against a fake store and fake backends: no llama.cpp, no files."""

from dataclasses import replace
from pathlib import PurePath
from typing import Any

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import VerifiedModel
from agent_pfc.core.common.settings import (
    ClientSettings,
    CompactionSettings,
    ComputeSettings,
    LoggingSettings,
    ModelChoice,
    ModelMode,
    RetrievalSettings,
    ServerSettings,
    Settings,
)
from agent_pfc.core.runtime.factory import build_embedder, build_inference_model
from agent_pfc.core.runtime.llama_embedder import LlamaEmbedder
from agent_pfc.core.runtime.llama_inference import LlamaInferenceModel
from agent_pfc.core.utils.files import FileIdentity

LOCAL_EMBEDDING = ModelChoice(
    mode=ModelMode.LOCAL, provider="hf", model="owner/embed", file="embed.gguf"
)
LOCAL_INFERENCE = ModelChoice(
    mode=ModelMode.LOCAL, provider="hf", model="owner/chat", file="chat.gguf"
)
EXTERNAL = ModelChoice(mode=ModelMode.EXTERNAL, provider="acme", model="big-one")


def _settings(**changes: Any) -> Settings:
    base = Settings(
        embedding_model=LOCAL_EMBEDDING,
        inference_model=LOCAL_INFERENCE,
        send_history=False,
        server=ServerSettings(),
        archive_sessions=False,
        retrieval=RetrievalSettings(),
        compaction=CompactionSettings(),
        logging=LoggingSettings(directory="/tmp/logs"),
        client=ClientSettings(),
    )
    return replace(base, **changes)


class FakeStore:
    """Returns a file named after the choice, or raises; records every call."""

    def __init__(self, error: Failure | None = None) -> None:
        self.calls: list[ModelChoice] = []
        self._error = error

    def ensure(self, choice: ModelChoice) -> VerifiedModel:
        self.calls.append(choice)
        if self._error is not None:
            raise self._error
        return VerifiedModel(
            path=PurePath("/models") / choice.provider / (choice.file or ""),
            sha256="0" * 64,
            identity=FileIdentity(1, 2, 3, 4),
        )


class Loads:
    """Stands in for the two load methods, recording what they were given."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.embedder: list[tuple[str, VerifiedModel, int, ComputeSettings]] = []
        self.inference: list[tuple[str, VerifiedModel, int, ComputeSettings]] = []
        self.error: Failure | None = None

        def embedder(
            name: str, file: VerifiedModel, context: int, compute: ComputeSettings
        ) -> object:
            self.embedder.append((name, file, context, compute))
            if self.error:
                raise self.error
            return ("embedder", name)

        def inference(
            name: str, file: VerifiedModel, context: int, compute: ComputeSettings
        ) -> object:
            self.inference.append((name, file, context, compute))
            if self.error:
                raise self.error
            return ("inference", name)

        monkeypatch.setattr(LlamaEmbedder, "load", embedder)
        monkeypatch.setattr(LlamaInferenceModel, "load", inference)


@pytest.fixture
def loads(monkeypatch: pytest.MonkeyPatch) -> Loads:
    return Loads(monkeypatch)


def test_an_external_inference_choice_is_refused_naming_it_before_the_store_is_called(
    loads: Loads,
) -> None:
    for allowed, expected in ((False, "send_history is false"), (True, "no external")):
        store = FakeStore()
        settings = _settings(inference_model=EXTERNAL, send_history=allowed)
        with pytest.raises(Failure) as raised:
            build_inference_model(settings, store)
        assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
        assert "acme/big-one" in raised.value.message
        assert expected in raised.value.message
        # With history allowed it does not say the setting is the cause.
        assert ("send_history" in raised.value.message) is (not allowed)
        assert store.calls == []
    assert loads.inference == []


@pytest.mark.parametrize("allowed", [False, True])
def test_an_external_embedding_choice_is_refused_naming_it(
    loads: Loads, allowed: bool
) -> None:
    store = FakeStore()
    settings = _settings(embedding_model=EXTERNAL, send_history=allowed)
    with pytest.raises(Failure) as raised:
        build_embedder(settings, store)
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert "acme/big-one" in raised.value.message
    assert "send_history" not in raised.value.message
    assert store.calls == []
    assert loads.embedder == []


def test_a_local_choice_is_built_from_the_file_the_store_returned(
    loads: Loads,
) -> None:
    store = FakeStore()
    settings = _settings()
    assert build_embedder(settings, store) == ("embedder", "hf/owner/embed")
    assert build_inference_model(settings, store) == ("inference", "hf/owner/chat")
    assert store.calls == [LOCAL_EMBEDDING, LOCAL_INFERENCE]
    assert loads.embedder[0][1].path == PurePath("/models/hf/embed.gguf")
    assert loads.inference[0][1].path == PurePath("/models/hf/chat.gguf")


def test_the_two_choices_are_built_independently(loads: Loads) -> None:
    store = FakeStore()
    # An external inference choice does not stop the embedder from being built.
    settings = _settings(inference_model=EXTERNAL)
    assert build_embedder(settings, store) == ("embedder", "hf/owner/embed")
    assert store.calls == [LOCAL_EMBEDDING]
    # And the other way round.
    store = FakeStore()
    settings = _settings(embedding_model=EXTERNAL)
    assert build_inference_model(settings, store) == ("inference", "hf/owner/chat")
    assert store.calls == [LOCAL_INFERENCE]


def test_two_builds_of_one_choice_load_two_models_and_keep_none(
    loads: Loads,
) -> None:
    store = FakeStore()
    first = build_embedder(_settings(), store)
    second = build_embedder(_settings(), store)
    assert first == second
    assert len(loads.embedder) == len(store.calls) == 2


@pytest.mark.parametrize(
    "error",
    [
        Failure(FailureKind.INVALID_CONFIGURATION, "hf/owner/chat is not listed"),
        Failure(FailureKind.BACKEND_FAILED, "hf/owner/chat download failed"),
    ],
)
def test_a_failed_store_is_raised_as_it_is_and_no_other_model_is_tried(
    loads: Loads, error: Failure
) -> None:
    store = FakeStore(error)
    for build in (build_embedder, build_inference_model):
        with pytest.raises(Failure) as raised:
            build(_settings(), store)
        assert raised.value is error
    assert len(store.calls) == 2
    assert loads.embedder == loads.inference == []


def test_a_failed_load_is_raised_as_it_is_and_no_other_model_is_tried(
    loads: Loads,
) -> None:
    loads.error = Failure(FailureKind.BACKEND_FAILED, "hf/owner/chat not loaded")
    store = FakeStore()
    for build in (build_embedder, build_inference_model):
        with pytest.raises(Failure) as raised:
            build(_settings(), store)
        assert raised.value is loads.error
    # One try each: the file of each choice, and nothing else.
    assert store.calls == [LOCAL_EMBEDDING, LOCAL_INFERENCE]
    assert len(loads.embedder) == len(loads.inference) == 1


def test_send_history_true_with_local_models_changes_nothing(loads: Loads) -> None:
    results = []
    for allowed in (False, True):
        store = FakeStore()
        settings = _settings(send_history=allowed)
        results.append(
            (
                build_embedder(settings, store),
                build_inference_model(settings, store),
                store.calls,
            )
        )
    assert results[0] == results[1]


def test_each_model_is_loaded_with_the_context_size_of_its_setting(
    loads: Loads,
) -> None:
    settings = _settings(inference_context_tokens=4096, embedding_context_tokens=1024)
    build_embedder(settings, FakeStore())
    build_inference_model(settings, FakeStore())
    assert loads.embedder[0][2] == 1024
    assert loads.inference[0][2] == 4096
    # The defaults are used when nothing is set.
    build_embedder(_settings(), FakeStore())
    build_inference_model(_settings(), FakeStore())
    assert loads.embedder[1][2] == 2048
    assert loads.inference[1][2] == 8192


def test_each_loader_gets_its_own_compute_settings(loads: Loads) -> None:
    embedding = ComputeSettings(threads=2, gpu_layers=0)
    inference = ComputeSettings(threads=7, gpu_layers=5)
    settings = _settings(embedding_compute=embedding, inference_compute=inference)
    build_embedder(settings, FakeStore())
    build_inference_model(settings, FakeStore())
    assert loads.embedder[0][3] is embedding
    assert loads.inference[0][3] is inference
