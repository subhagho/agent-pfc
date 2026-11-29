"""The settings every process shares, with their defaults.

Each definition checks its values, and names a rejected one as the settings file
does. A ModelChoice does not know which model it chooses, so it names only its
own field.
"""

import math
from dataclasses import dataclass
from pathlib import PurePath

from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_text


@dataclass(frozen=True, kw_only=True)
class ModelChoice:
    """A model by where it comes from and which file of it. Naming only."""

    source: str
    file: str

    def __post_init__(self) -> None:
        require_text("source", self.source)
        require_text("file", self.file)


@dataclass(frozen=True, kw_only=True)
class ServerSettings:
    """Where the memory server listens."""

    # Any address: it is not restricted to this machine.
    host: str = "127.0.0.1"
    port: int = 7737

    def __post_init__(self) -> None:
        require_text("server.host", self.host)
        if _require_count("server.port", self.port) > 65535:
            raise _invalid("server.port must be from 1 to 65535")


@dataclass(frozen=True, kw_only=True)
class RetrievalSettings:
    """How much a query returns."""

    max_results: int = 20
    # None means no score threshold.
    min_score: float | None = None

    def __post_init__(self) -> None:
        _require_count("retrieval.max_results", self.max_results)
        score: object = self.min_score
        if score is None:
            return
        if (
            not isinstance(score, int | float)
            or isinstance(score, bool)
            # A whole number is finite, and a huge one overflows isfinite.
            or (isinstance(score, float) and not math.isfinite(score))
        ):
            raise _invalid("retrieval.min_score must be a finite number")


@dataclass(frozen=True, kw_only=True)
class CompactionSettings:
    """How often the store is compacted, and when history is purged."""

    interval_minutes: int = 360
    # None means history is never purged.
    purge_after_days: int | None = None

    def __post_init__(self) -> None:
        _require_count("compaction.interval_minutes", self.interval_minutes)
        if self.purge_after_days is not None:
            _require_count("compaction.purge_after_days", self.purge_after_days)


@dataclass(frozen=True, kw_only=True)
class LoggingSettings:
    """Where activity files are written, what is recorded and for how long."""

    directory: str
    level: ActivityLevel = ActivityLevel.INFO
    max_size_mb: int = 10
    keep_days: int = 7

    def __post_init__(self) -> None:
        # A leading '~' is not expanded, so it is not absolute either.
        directory = require_text("logging.directory", self.directory)
        if not PurePath(directory).is_absolute():
            raise _invalid("logging.directory must be an absolute path")
        # No file system accepts one, and using such a path raises ValueError.
        if "\0" in directory:
            raise _invalid("logging.directory must not contain a NUL character")
        if not isinstance(self.level, ActivityLevel):
            raise _invalid("logging.level must be debug, info, warning or error")
        _require_count("logging.max_size_mb", self.max_size_mb)
        _require_count("logging.keep_days", self.keep_days)


@dataclass(frozen=True, kw_only=True)
class Settings:
    """One checked set of settings."""

    embedding_model: ModelChoice
    extraction_model: ModelChoice
    server: ServerSettings
    archive_sessions: bool
    retrieval: RetrievalSettings
    compaction: CompactionSettings
    logging: LoggingSettings

    def __post_init__(self) -> None:
        for name, value, expected in (
            ("models.embedding", self.embedding_model, ModelChoice),
            ("models.extraction", self.extraction_model, ModelChoice),
            ("server", self.server, ServerSettings),
            ("retrieval", self.retrieval, RetrievalSettings),
            ("compaction", self.compaction, CompactionSettings),
            ("logging", self.logging, LoggingSettings),
        ):
            if not isinstance(value, expected):
                raise _invalid(f"{name} must be a {expected.__name__}")
        if not isinstance(self.archive_sessions, bool):
            raise _invalid("archive_sessions must be true or false")


def _require_count(name: str, value: object) -> int:
    # bool is a subclass of int.
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise _invalid(f"{name} must be a whole number, one or more")
    return value


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
