"""The settings every process shares, with their defaults.

Each definition checks its values, and names a rejected one as the settings file
does. A ModelChoice does not know which model it chooses, so it names only its
own field.
"""

import math
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import PurePath

from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_relative_path, require_text


class ModelMode(StrEnum):
    """Where a model runs."""

    LOCAL = "local"
    EXTERNAL = "external"


@dataclass(frozen=True, kw_only=True)
class ModelChoice:
    """A model by who supplies it and, if local, which file of it. Naming only."""

    mode: ModelMode
    # For a local model, where it is downloaded from.
    provider: str
    model: str
    file: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.mode, ModelMode):
            raise _invalid("mode must be local or external")
        require_text("provider", self.provider)
        require_text("model", self.model)
        if self.mode is ModelMode.EXTERNAL:
            if self.file is not None:
                raise _invalid("file must be absent for an external model")
            return
        if self.file is None:
            raise _invalid("file is required for a local model")
        _require_download_names(self.provider, self.model, self.file)


@dataclass(frozen=True, kw_only=True)
class ComputeSettings:
    """What a local model computes with. It names only its own field."""

    # None means half the machine's cores, and at least one.
    threads: int | None = None
    # How many of the model's layers run on a GPU: -1 is all of them, 0 none.
    gpu_layers: int = -1

    def __post_init__(self) -> None:
        if self.threads is not None:
            if _require_count("threads", self.threads) > MAX_COMPUTE_VALUE:
                raise _invalid(f"threads must be at most {MAX_COMPUTE_VALUE}")
        layers = self.gpu_layers
        # bool is a subclass of int.
        if not isinstance(layers, int) or isinstance(layers, bool) or layers < -1:
            raise _invalid("gpu_layers must be a whole number, -1 or more")
        if layers > MAX_COMPUTE_VALUE:
            raise _invalid(f"gpu_layers must be at most {MAX_COMPUTE_VALUE}")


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
    """How much a query fetches and returns."""

    # What the store gives for each query phrase, before the server merges them.
    candidates: int = 20
    # What a query returns for each phrase.
    max_results: int = 5
    # None means no score threshold.
    min_score: float | None = None

    def __post_init__(self) -> None:
        _require_count("retrieval.candidates", self.candidates)
        _require_count("retrieval.max_results", self.max_results)
        if self.candidates < self.max_results:
            raise _invalid(
                "retrieval.candidates must not be below retrieval.max_results"
            )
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
    """Where activity files are written, what is recorded and for how long.

    `keep_days` is the number of days of files kept, today counted as the first.
    """

    directory: str
    level: ActivityLevel = ActivityLevel.INFO
    max_size_mb: int = 10
    keep_days: int = 7

    def __post_init__(self) -> None:
        # A leading '~' is not expanded, so it is not absolute either.
        directory = require_text("logging.directory", self.directory)
        if not PurePath(directory).is_absolute():
            raise _invalid("logging.directory must be an absolute path")
        if not isinstance(self.level, ActivityLevel):
            raise _invalid("logging.level must be debug, info, warning or error")
        _require_count("logging.max_size_mb", self.max_size_mb)
        _require_count("logging.keep_days", self.keep_days)


# The longest a time limit may be: an hour.
MAX_TIME_LIMIT_SECONDS = 3600
# The largest signed 32-bit number: a larger compute setting would wrap around
# where a model is run.
MAX_COMPUTE_VALUE = 2**31 - 1


@dataclass(frozen=True, kw_only=True)
class ClientSettings:
    """How long a client waits for the memory server."""

    # To make the connection.
    connect_timeout_seconds: float = 2.0
    # For the whole request, answer included.
    request_timeout_seconds: float = 30.0

    def __post_init__(self) -> None:
        _require_limit("client.connect_timeout_seconds", self.connect_timeout_seconds)
        _require_limit("client.request_timeout_seconds", self.request_timeout_seconds)


# The fewest tokens a model may be loaded to hold, and the defaults.
MIN_CONTEXT_TOKENS = 512
DEFAULT_INFERENCE_CONTEXT_TOKENS = 8192
DEFAULT_EMBEDDING_CONTEXT_TOKENS = 2048


@dataclass(frozen=True, kw_only=True)
class Settings:
    """One checked set of settings."""

    embedding_model: ModelChoice
    # Used for all inference work.
    inference_model: ModelChoice
    # Whether conversation history may be sent to an external inference model.
    send_history: bool
    server: ServerSettings
    archive_sessions: bool
    retrieval: RetrievalSettings
    compaction: CompactionSettings
    logging: LoggingSettings
    client: ClientSettings = field(default_factory=ClientSettings)
    # How many tokens each model is loaded to hold at once.
    inference_context_tokens: int = DEFAULT_INFERENCE_CONTEXT_TOKENS
    embedding_context_tokens: int = DEFAULT_EMBEDDING_CONTEXT_TOKENS
    inference_compute: ComputeSettings = field(default_factory=ComputeSettings)
    embedding_compute: ComputeSettings = field(default_factory=ComputeSettings)

    def __post_init__(self) -> None:
        for name, value, expected in (
            ("models.embedding", self.embedding_model, ModelChoice),
            ("models.inference", self.inference_model, ModelChoice),
            ("server", self.server, ServerSettings),
            ("retrieval", self.retrieval, RetrievalSettings),
            ("compaction", self.compaction, CompactionSettings),
            ("logging", self.logging, LoggingSettings),
            ("client", self.client, ClientSettings),
            ("models.inference", self.inference_compute, ComputeSettings),
            ("models.embedding", self.embedding_compute, ComputeSettings),
        ):
            if not isinstance(value, expected):
                raise _invalid(f"{name} must be a {expected.__name__}")
        for name, flag in (
            ("models.inference.send_history", self.send_history),
            ("archive_sessions", self.archive_sessions),
        ):
            if not isinstance(flag, bool):
                raise _invalid(f"{name} must be true or false")
        for name, size in (
            ("models.inference.context_tokens", self.inference_context_tokens),
            ("models.embedding.context_tokens", self.embedding_context_tokens),
        ):
            # bool is a subclass of int.
            if (
                not isinstance(size, int)
                or isinstance(size, bool)
                or size < MIN_CONTEXT_TOKENS
            ):
                raise _invalid(
                    f"{name} must be a whole number, {MIN_CONTEXT_TOKENS} or more"
                )


def _require_download_names(provider: str, model: str, file: str) -> None:
    """The names of a local model, which say where its download is kept.

    None may lead out of that folder. The provider is one folder name, and no
    part may hold ':', which on Windows can name a drive or a hidden stream.
    """
    for field, value in (("provider", provider), ("model", model), ("file", file)):
        require_relative_path(field, value)
        if ":" in value:
            raise _invalid(f"{field} must not contain ':' for a local model")
    if "/" in provider:
        raise _invalid("provider must not contain '/' for a local model")


def _require_count(name: str, value: object) -> int:
    # bool is a subclass of int.
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise _invalid(f"{name} must be a whole number, one or more")
    return value


def _require_limit(name: str, value: object) -> None:
    # bool is a subclass of int, and a whole number is finite: a huge one would
    # overflow isfinite, so only a float is tested with it.
    if (
        not isinstance(value, int | float)
        or isinstance(value, bool)
        or (isinstance(value, float) and not math.isfinite(value))
        or not 0 < value <= MAX_TIME_LIMIT_SECONDS
    ):
        raise _invalid(
            f"{name} must be a number of seconds above 0 and at most "
            f"{MAX_TIME_LIMIT_SECONDS}"
        )


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
