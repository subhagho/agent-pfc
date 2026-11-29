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
    CompactionSettings,
    LoggingSettings,
    ModelChoice,
    RetrievalSettings,
    ServerSettings,
    Settings,
)

DIRECTORY = str(Path.cwd() / "logs")
MODEL = ModelChoice(source="owner/model", file="model.gguf")
SETTINGS = Settings(
    embedding_model=MODEL,
    extraction_model=MODEL,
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
    assert RetrievalSettings() == RetrievalSettings(max_results=20, min_score=None)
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
        (ModelChoice, "source file"),
        (ServerSettings, "host port"),
        (RetrievalSettings, "max_results min_score"),
        (CompactionSettings, "interval_minutes purge_after_days"),
        (LoggingSettings, "directory level max_size_mb keep_days"),
        (
            Settings,
            (
                "embedding_model extraction_model server archive_sessions "
                "retrieval compaction logging"
            ),
        ),
        (ActivityRecord, "at process level event message"),
    ],
)
def test_field_names_match_the_contract(definition: type, names: str) -> None:
    assert [field.name for field in fields(definition)] == names.split()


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
        lambda: RetrievalSettings(max_results=1, min_score=-1.5),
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


@pytest.mark.parametrize(
    ("definition", "name", "value"),
    [
        (ServerSettings(), "server.host", ""),
        (ServerSettings(), "server.host", 127),
        (ServerSettings(), "server.port", 0),
        (ServerSettings(), "server.port", 65536),
        (ServerSettings(), "server.port", True),
        (ServerSettings(), "server.port", "7737"),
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
        (MODEL, "source", " "),
        (MODEL, "file", None),
        (SETTINGS, "models.embedding", "owner/model"),
        (SETTINGS, "models.extraction", None),
        (SETTINGS, "server", None),
        (SETTINGS, "archive_sessions", 1),
        (SETTINGS, "retrieval", {}),
        (SETTINGS, "compaction", RetrievalSettings()),
        (SETTINGS, "logging", DIRECTORY),
    ],
)
def test_a_wrong_setting_is_rejected_naming_it(
    definition: Any, name: str, value: object
) -> None:
    attribute = {
        "models.embedding": "embedding_model",
        "models.extraction": "extraction_model",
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
