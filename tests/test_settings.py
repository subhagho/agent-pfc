"""The settings and activity definitions."""

from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields, replace
from pathlib import Path
from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.activity import ActivityLevel, ActivityRecord
from agent_pfc.core.common.failures import Failure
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

DIRECTORY = str(Path.cwd() / "logs")
MODEL = ModelChoice(
    mode=ModelMode.LOCAL, provider="huggingface", model="owner/model", file="m.gguf"
)
EXTERNAL = ModelChoice(
    mode=ModelMode.EXTERNAL, provider="anthropic", model="claude-haiku-5-5"
)
SETTINGS = Settings(
    embedding_model=MODEL,
    inference_model=MODEL,
    send_history=False,
    server=ServerSettings(),
    archive_sessions=False,
    retrieval=RetrievalSettings(),
    compaction=CompactionSettings(),
    logging=LoggingSettings(directory=DIRECTORY),
)
SERVER = ServerSettings()
RECORD = ActivityRecord(
    at="2026-11-29T10:00:00+00:00",
    process="worker",
    level=ActivityLevel.INFO,
    event="started",
    message="The worker started.",
)


def test_declared_defaults_match_the_design() -> None:
    assert ServerSettings() == ServerSettings(host="127.0.0.1", port=7737)
    assert RetrievalSettings() == RetrievalSettings(
        candidates=20, max_results=5, min_score=None
    )
    assert CompactionSettings() == CompactionSettings(
        interval_minutes=360, purge_after_days=None
    )
    assert LoggingSettings(directory=DIRECTORY) == LoggingSettings(
        directory=DIRECTORY, level=ActivityLevel.INFO, max_size_mb=10, keep_days=7
    )
    assert LoggingSettings(directory=DIRECTORY).level == "info"


@pytest.mark.parametrize(
    ("definition", "names"),
    [
        (ModelChoice, "mode provider model file"),
        (ComputeSettings, "threads gpu_layers"),
        (ServerSettings, "host port"),
        (RetrievalSettings, "candidates max_results min_score"),
        (CompactionSettings, "interval_minutes purge_after_days"),
        (LoggingSettings, "directory level max_size_mb keep_days"),
        (
            Settings,
            (
                "embedding_model inference_model send_history server "
                "archive_sessions retrieval compaction logging client "
                "inference_context_tokens embedding_context_tokens "
                "inference_compute embedding_compute"
            ),
        ),
        (ActivityRecord, "at process level event message"),
    ],
)
def test_field_names_match_the_contract(definition: type, names: str) -> None:
    assert [field.name for field in fields(definition)] == names.split()


def test_model_modes_are_the_contracts() -> None:
    assert [mode.value for mode in ModelMode] == ["local", "external"]


def test_a_local_and_an_external_model_choice_keep_their_values() -> None:
    assert (MODEL.mode, MODEL.provider, MODEL.model, MODEL.file) == (
        "local",
        "huggingface",
        "owner/model",
        "m.gguf",
    )
    assert EXTERNAL.file is None
    # An external model's name is the provider's, whatever it looks like.
    for name in ("owner/model:latest", "/models/x", "a\\..\\b"):
        assert replace(EXTERNAL, model=name).model == name
    # Nor is an external provider's name a folder.
    assert replace(EXTERNAL, provider="a/b:c").provider == "a/b:c"
    nested = replace(MODEL, file="quantized/m.gguf")
    assert nested.file == "quantized/m.gguf"


def test_history_may_be_allowed_with_either_kind_of_model() -> None:
    for model in (MODEL, EXTERNAL):
        allowed = replace(SETTINGS, inference_model=model, send_history=True)
        assert allowed.send_history is True


@pytest.mark.parametrize(
    ("choice", "field", "value"),
    [
        (MODEL, "mode", "local"),
        (MODEL, "mode", None),
        (MODEL, "provider", " "),
        (MODEL, "provider", 1),
        (EXTERNAL, "model", ""),
        (EXTERNAL, "model", None),
        (EXTERNAL, "model", "private\0"),
        (EXTERNAL, "file", "private.gguf"),
        (MODEL, "file", None),
        (MODEL, "file", " "),
        (MODEL, "file", 1),
        (MODEL, "model", "/private"),
        (MODEL, "model", "private/../model"),
        (MODEL, "model", "private\\model"),
        (MODEL, "file", "../private.gguf"),
        (MODEL, "file", "/private.gguf"),
        (MODEL, "file", "c:/private.gguf"),
        # A drive or a stream further along the path.
        (MODEL, "model", "owner/d:private"),
        (MODEL, "file", "sub/d:private"),
        (MODEL, "file", "private.gguf:stream"),
        (MODEL, "provider", "private/name"),
        (MODEL, "provider", "private\\name"),
        (MODEL, "provider", ".."),
        (MODEL, "provider", "."),
        (MODEL, "provider", "d:private"),
        (MODEL, "provider", "name:private"),
    ],
)
def test_a_wrong_model_choice_is_rejected_naming_the_field_and_no_value(
    choice: ModelChoice, field: str, value: object
) -> None:
    changes: dict[str, Any] = {field: value}
    assert_invalid(field, lambda: replace(choice, **changes))
    with pytest.raises(Failure) as raised:
        replace(choice, **changes)
    assert "private" not in raised.value.message


def test_activity_levels_are_the_contracts() -> None:
    assert [level.value for level in ActivityLevel] == [
        "debug",
        "info",
        "warning",
        "error",
    ]


@pytest.mark.parametrize(
    "build",
    [
        lambda: ServerSettings(host="0.0.0.0", port=1),
        lambda: ServerSettings(host="::", port=65535),
        lambda: RetrievalSettings(candidates=1, max_results=1, min_score=-1.5),
        lambda: RetrievalSettings(candidates=7, max_results=7),
        lambda: RetrievalSettings(min_score=0),
        lambda: RetrievalSettings(min_score=10**400),
        lambda: CompactionSettings(interval_minutes=1, purge_after_days=1),
        lambda: LoggingSettings(directory=DIRECTORY, max_size_mb=1, keep_days=1),
        lambda: replace(SETTINGS, archive_sessions=True),
    ],
)
def test_each_setting_accepts_the_edges_of_its_range(
    build: Callable[[], object],
) -> None:
    build()


def test_a_fetch_limit_below_the_result_limit_is_refused_naming_it() -> None:
    assert_invalid(
        "retrieval.candidates", lambda: RetrievalSettings(max_results=21)
    )
    assert_invalid(
        "retrieval.candidates",
        lambda: RetrievalSettings(candidates=4, max_results=5),
    )


@pytest.mark.parametrize(
    ("definition", "name", "value"),
    [
        (ServerSettings(), "server.host", ""),
        (ServerSettings(), "server.host", 127),
        (ServerSettings(), "server.port", 0),
        (ServerSettings(), "server.port", 65536),
        (ServerSettings(), "server.port", True),
        (ServerSettings(), "server.port", "7737"),
        (RetrievalSettings(), "retrieval.candidates", 0),
        (RetrievalSettings(), "retrieval.candidates", 2.5),
        (RetrievalSettings(), "retrieval.candidates", True),
        (RetrievalSettings(), "retrieval.candidates", 4),
        (RetrievalSettings(), "retrieval.max_results", 0),
        (RetrievalSettings(), "retrieval.max_results", 2.5),
        (RetrievalSettings(), "retrieval.max_results", True),
        (RetrievalSettings(), "retrieval.min_score", float("nan")),
        (RetrievalSettings(), "retrieval.min_score", float("inf")),
        (RetrievalSettings(), "retrieval.min_score", True),
        (RetrievalSettings(), "retrieval.min_score", "high"),
        (CompactionSettings(), "compaction.interval_minutes", 0),
        (CompactionSettings(), "compaction.interval_minutes", None),
        (CompactionSettings(), "compaction.purge_after_days", 0),
        (CompactionSettings(), "compaction.purge_after_days", False),
        (SETTINGS.logging, "logging.directory", "relative/logs"),
        (SETTINGS.logging, "logging.directory", "~/logs"),
        (SETTINGS.logging, "logging.directory", ""),
        (SETTINGS.logging, "logging.directory", Path(DIRECTORY)),
        (SETTINGS.logging, "logging.directory", f"{DIRECTORY}\0logs"),
        (SETTINGS.logging, "logging.level", "info"),
        (SETTINGS.logging, "logging.level", "verbose"),
        (SETTINGS.logging, "logging.max_size_mb", 0),
        (SETTINGS.logging, "logging.max_size_mb", True),
        (SETTINGS.logging, "logging.keep_days", -7),
        (SETTINGS, "models.embedding", "owner/model"),
        (SETTINGS, "models.inference", None),
        (SETTINGS, "models.inference.send_history", 1),
        (SETTINGS, "models.inference.send_history", None),
        (SETTINGS, "models.inference.send_history", "true"),
        (SETTINGS, "server", None),
        (SETTINGS, "archive_sessions", 1),
        (SETTINGS, "retrieval", {}),
        (SETTINGS, "compaction", RetrievalSettings()),
        (SETTINGS, "logging", DIRECTORY),
        (SETTINGS, "client", 30),
    ],
)
def test_a_wrong_setting_is_rejected_naming_it(
    definition: Any, name: str, value: object
) -> None:
    attribute = {
        "models.embedding": "embedding_model",
        "models.inference": "inference_model",
        "models.inference.context_tokens": "inference_context_tokens",
        "models.embedding.context_tokens": "embedding_context_tokens",
    }.get(name, name.rpartition(".")[2])
    assert_invalid(name, lambda: replace(definition, **{attribute: value}))


@pytest.mark.parametrize(
    "build",
    [
        lambda: LoggingSettings(directory="private/folder"),
        lambda: replace(SETTINGS.logging, level="private"),  # type: ignore[arg-type]
        lambda: replace(SERVER, port="private"),  # type: ignore[arg-type]
        lambda: replace(RECORD, at="private"),
    ],
)
def test_a_rejection_does_not_repeat_the_value(build: Callable[[], object]) -> None:
    with pytest.raises(Failure) as raised:
        build()
    assert "private" not in raised.value.message


@pytest.mark.parametrize(
    "definition", [MODEL, ServerSettings(), SETTINGS.logging, SETTINGS, RECORD]
)
def test_definitions_cannot_be_changed(definition: Any) -> None:
    with pytest.raises(FrozenInstanceError):
        setattr(definition, fields(definition)[0].name, "other")


def test_an_activity_record_keeps_its_values() -> None:
    assert RECORD.level == "info"
    assert replace(RECORD, message="").message == ""


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("at", "2026-11-29T10:00:00"),
        ("at", None),
        ("process", ""),
        ("level", "info"),
        ("level", "critical"),
        ("event", " "),
        ("message", None),
    ],
)
def test_an_invalid_activity_record_is_rejected_naming_the_field(
    name: str, value: object
) -> None:
    changes: dict[str, Any] = {name: value}
    assert_invalid(name, lambda: replace(RECORD, **changes))


def test_client_settings_have_the_defaults_and_accept_both_bounds() -> None:
    assert (
        ClientSettings().connect_timeout_seconds,
        ClientSettings().request_timeout_seconds,
    ) == (2.0, 30.0)
    for limit in (0.001, 1, 3600, 3600.0):
        settings = ClientSettings(
            connect_timeout_seconds=limit, request_timeout_seconds=limit
        )
        assert settings.connect_timeout_seconds == limit


@pytest.mark.parametrize(
    "field", ["connect_timeout_seconds", "request_timeout_seconds"]
)
@pytest.mark.parametrize(
    "limit",
    [0, 0.0, -1, 3600.001, 3601, float("nan"), float("inf"), -float("inf")]
    + [True, False, "5", None, 10**400],
)
def test_client_settings_refuse_a_bad_limit_naming_the_field(
    field: str, limit: object
) -> None:
    arguments: dict[str, Any] = {field: limit}
    assert_invalid(f"client.{field}", lambda: ClientSettings(**arguments))


def test_settings_have_a_client_field_with_a_default() -> None:
    assert SETTINGS.client == ClientSettings()
    other = ClientSettings(connect_timeout_seconds=5)
    assert replace(SETTINGS, client=other).client is other


def test_the_context_sizes_default_to_8192_and_2048() -> None:
    assert SETTINGS.inference_context_tokens == 8192
    assert SETTINGS.embedding_context_tokens == 2048


@pytest.mark.parametrize(
    "name", ["models.inference.context_tokens", "models.embedding.context_tokens"]
)
@pytest.mark.parametrize("value", [511, 0, -1, True, 2048.0, "2048", None])
def test_a_bad_context_size_is_refused_naming_its_setting(
    name: str, value: object
) -> None:
    attribute = name.split(".")[1] + "_context_tokens"
    changes: dict[str, Any] = {attribute: value}
    assert_invalid(name, lambda: replace(SETTINGS, **changes))


def test_the_smallest_context_size_is_accepted() -> None:
    allowed = replace(SETTINGS, inference_context_tokens=512)
    assert allowed.inference_context_tokens == 512


def test_compute_settings() -> None:
    assert ComputeSettings() == ComputeSettings(threads=None, gpu_layers=-1)
    assert SETTINGS.inference_compute == ComputeSettings()
    assert SETTINGS.embedding_compute == ComputeSettings()
    for threads in (None, 1, 64, 2**31 - 1):
        assert ComputeSettings(threads=threads).threads == threads
    for layers in (-1, 0, 100, 2**31 - 1):
        assert ComputeSettings(gpu_layers=layers).gpu_layers == layers


@pytest.mark.parametrize("value", [0, -1, True, 2.0, "4", 2**31, 2**32])
def test_a_bad_thread_count_is_refused_naming_it(value: object) -> None:
    arguments: dict[str, Any] = {"threads": value}
    assert_invalid("threads", lambda: ComputeSettings(**arguments))


@pytest.mark.parametrize("value", [-2, True, 1.0, "0", None, 2**31, 2**32])
def test_a_bad_gpu_layer_count_is_refused_naming_it(value: object) -> None:
    arguments: dict[str, Any] = {"gpu_layers": value}
    assert_invalid("gpu_layers", lambda: ComputeSettings(**arguments))


@pytest.mark.parametrize("name", ["inference", "embedding"])
def test_settings_refuse_compute_settings_of_another_type(name: str) -> None:
    changes: dict[str, Any] = {f"{name}_compute": {"threads": 4}}
    assert_invalid(f"models.{name}", lambda: replace(SETTINGS, **changes))


def test_compaction_settings_still_refuse_a_bad_count_after_the_checker_moved() -> None:
    for field in ("interval_minutes", "purge_after_days"):
        for bad in (0, -1, 1.5, True):
            arguments: dict[str, Any] = {field: bad}
            assert_invalid(
                f"compaction.{field}", lambda: CompactionSettings(**arguments)
            )
    ok = CompactionSettings(interval_minutes=1, purge_after_days=1)
    assert (ok.interval_minutes, ok.purge_after_days) == (1, 1)
