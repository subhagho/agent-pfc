"""Reading the settings file, which is TOML, optional and never written here."""

import tomllib
from collections.abc import Collection
from dataclasses import fields
from pathlib import Path
from typing import Any

from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.locations import Locations
from agent_pfc.core.common.settings import (
    DEFAULT_EMBEDDING_CONTEXT_TOKENS,
    DEFAULT_INFERENCE_CONTEXT_TOKENS,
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

DEFAULT_EMBEDDING_MODEL = ModelChoice(
    mode=ModelMode.LOCAL,
    provider="huggingface",
    model="Qwen/Qwen3-Embedding-0.6B-GGUF",
    file="Qwen3-Embedding-0.6B-Q8_0.gguf",
)
DEFAULT_INFERENCE_MODEL = ModelChoice(
    mode=ModelMode.LOCAL,
    provider="huggingface",
    model="google/gemma-4-E2B-it-qat-q4_0-gguf",
    file="gemma-4-E2B_q4_0-it.gguf",
)

_TOP_NAMES = (
    "archive_sessions",
    "models",
    "server",
    "retrieval",
    "compaction",
    "logging",
    "client",
)
_MODEL_NAMES = ("embedding", "inference")
# What a table that chooses a model must state; a local one needs a file too.
_REQUIRED_OF_A_CHOICE = ("mode", "provider", "model")


def load_settings(locations: Locations) -> Settings:
    """The settings of the file, with a default for everything it leaves out.

    A file that cannot be used raises an invalid_configuration Failure naming the
    file and, where there is one, the setting.
    """
    file = Path(locations.config_file)
    try:
        return _settings(_read(file), str(locations.log_dir))
    except Failure as failure:
        raise Failure(
            FailureKind.INVALID_CONFIGURATION, f"{file}: {failure.message}"
        ) from failure


def _read(file: Path) -> dict[str, Any]:
    try:
        content = file.read_bytes()
    except FileNotFoundError:
        return {}
    except OSError as error:
        raise _invalid(f"cannot be read: {error.strerror}") from error
    try:
        # utf-8-sig drops the byte-order mark some editors write at the start.
        return tomllib.loads(content.decode("utf-8-sig"))
    except UnicodeDecodeError as error:
        raise _invalid("is not UTF-8") from error
    except tomllib.TOMLDecodeError as error:
        # The parser's message gives the line and column.
        raise _invalid(f"is not valid TOML: {error}") from error
    except (ValueError, RecursionError) as error:
        # A number too long to convert, or nesting too deep to follow.
        raise _invalid("is not valid TOML") from error


def _settings(document: dict[str, Any], log_directory: str) -> Settings:
    _require_known(document, _TOP_NAMES, "")
    models = _table(document, "models", "models", _MODEL_NAMES)
    compute = _names(ComputeSettings)
    embedding = _model_table(models, "embedding", "context_tokens", *compute)
    inference = _model_table(
        models, "inference", "send_history", "context_tokens", *compute
    )
    # Each may be set alone, which keeps the default model.
    embedding_tokens, embedding = _taken(
        embedding, "context_tokens", DEFAULT_EMBEDDING_CONTEXT_TOKENS
    )
    inference_tokens, inference = _taken(
        inference, "context_tokens", DEFAULT_INFERENCE_CONTEXT_TOKENS
    )
    send_history, inference = _taken(inference, "send_history", False)
    embedding_compute, embedding = _compute(embedding, "embedding")
    inference_compute, inference = _compute(inference, "inference")
    logging = _section(document, "logging", LoggingSettings)
    level = logging.get("level")
    if isinstance(level, str) and level in list(ActivityLevel):
        logging["level"] = ActivityLevel(level)
    return Settings(
        embedding_model=_model(embedding, "embedding", DEFAULT_EMBEDDING_MODEL),
        inference_model=_model(inference, "inference", DEFAULT_INFERENCE_MODEL),
        send_history=send_history,
        inference_context_tokens=inference_tokens,
        embedding_context_tokens=embedding_tokens,
        inference_compute=inference_compute,
        embedding_compute=embedding_compute,
        server=ServerSettings(**_section(document, "server", ServerSettings)),
        archive_sessions=document.get("archive_sessions", False),
        retrieval=RetrievalSettings(
            **_section(document, "retrieval", RetrievalSettings)
        ),
        compaction=CompactionSettings(
            **_section(document, "compaction", CompactionSettings)
        ),
        logging=LoggingSettings(**{"directory": log_directory, **logging}),
        client=ClientSettings(**_section(document, "client", ClientSettings)),
    )


def _taken(
    table: dict[str, Any] | None, key: str, default: Any
) -> tuple[Any, dict[str, Any] | None]:
    """The value of `key` in a model table, without it; none if the table is empty."""
    if table is None or key not in table:
        return default, table
    value = table.pop(key)
    return value, table or None


def _compute(
    table: dict[str, Any] | None, name: str
) -> tuple[ComputeSettings, dict[str, Any] | None]:
    """The compute settings in a model table, and the table without them."""
    values: dict[str, Any] = {}
    for key in _names(ComputeSettings):
        if table is not None and key in table:
            values[key], table = _taken(table, key, None)
    try:
        return ComputeSettings(**values), table
    except Failure as failure:
        raise _invalid(f"models.{name}.{failure.message}") from failure


def _model_table(
    models: dict[str, Any], name: str, *others: str
) -> dict[str, Any] | None:
    """The table of a model, which may hold `others` too; none if left out."""
    if name not in models:
        return None
    known = (*_names(ModelChoice), *others)
    return _table(models, name, f"models.{name}", known)


def _model(
    table: dict[str, Any] | None, name: str, default: ModelChoice
) -> ModelChoice:
    if table is None:
        return default
    dotted = f"models.{name}"
    # Half a choice is never completed from the default.
    for key in _REQUIRED_OF_A_CHOICE:
        if key not in table:
            raise _invalid(f"{dotted}.{key} is missing")
    mode = table["mode"]
    if isinstance(mode, str) and mode in list(ModelMode):
        table["mode"] = ModelMode(mode)
    try:
        return ModelChoice(**table)
    except Failure as failure:
        # The definition names only its own field.
        raise _invalid(f"{dotted}.{failure.message}") from failure


def _section(document: dict[str, Any], name: str, definition: type) -> dict[str, Any]:
    return _table(document, name, name, _names(definition))


def _names(definition: type) -> tuple[str, ...]:
    return tuple(field.name for field in fields(definition))


def _table(
    parent: dict[str, Any], name: str, dotted: str, known: Collection[str]
) -> dict[str, Any]:
    """A copy of the table of that name, empty when the file leaves it out."""
    table = parent.get(name, {})
    if not isinstance(table, dict):
        raise _invalid(f"{dotted} must be a table")
    _require_known(table, known, f"{dotted}.")
    return dict(table)


def _require_known(table: dict[str, Any], known: Collection[str], prefix: str) -> None:
    for name in table:
        if name not in known:
            raise _invalid(f"{prefix}{name} is not a recognised setting")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_CONFIGURATION, message)
