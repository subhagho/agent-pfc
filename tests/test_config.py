"""Loading the settings file."""

from pathlib import Path

import pytest

from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.locations import Locations
from agent_pfc.core.common.settings import (
    CompactionSettings,
    LoggingSettings,
    ModelChoice,
    RetrievalSettings,
    ServerSettings,
    Settings,
)
from agent_pfc.core.config.loader import load_settings
from agent_pfc.core.locations.layout import locate

EMBEDDING = ModelChoice(
    source="Qwen/Qwen3-Embedding-0.6B-GGUF",
    file="Qwen3-Embedding-0.6B-Q8_0.gguf",
)
EXTRACTION = ModelChoice(
    source="google/gemma-4-E2B-it-qat-q4_0-gguf",
    file="gemma-4-E2B_q4_0-it.gguf",
)


@pytest.fixture
def locations(tmp_path: Path) -> Locations:
    return locate(tmp_path / "home", tmp_path / "temp")


def _defaults(locations: Locations) -> Settings:
    return Settings(
        embedding_model=EMBEDDING,
        extraction_model=EXTRACTION,
        server=ServerSettings(),
        archive_sessions=False,
        retrieval=RetrievalSettings(),
        compaction=CompactionSettings(),
        logging=LoggingSettings(directory=str(locations.log_dir)),
    )


def _write(locations: Locations, content: str | bytes) -> None:
    file = Path(locations.config_file)
    file.parent.mkdir(parents=True)
    file.write_bytes(content.encode() if isinstance(content, str) else content)


def _load(locations: Locations, content: str | bytes) -> Settings:
    _write(locations, content)
    return load_settings(locations)


def _rejection(locations: Locations) -> str:
    with pytest.raises(Failure) as raised:
        load_settings(locations)
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    prefix = f"{locations.config_file}: "
    assert raised.value.message.startswith(prefix), raised.value.message
    return raised.value.message.removeprefix(prefix)


def test_a_missing_file_gives_every_default_and_writes_nothing(
    locations: Locations, tmp_path: Path
) -> None:
    assert load_settings(locations) == _defaults(locations)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "content",
    [
        "",
        "# nothing set\n",
        "[models]\n[server]\n[retrieval]\n[compaction]\n[logging]\n",
    ],
)
def test_an_empty_file_gives_every_default_and_writes_nothing(
    locations: Locations, tmp_path: Path, content: str
) -> None:
    _write(locations, content)
    before = sorted(tmp_path.rglob("*"))
    assert load_settings(locations) == _defaults(locations)
    assert sorted(tmp_path.rglob("*")) == before
    assert Path(locations.config_file).read_text() == content


def test_every_setting_in_the_file_is_returned(
    locations: Locations, tmp_path: Path
) -> None:
    directory = (tmp_path / "logs").as_posix()
    settings = _load(
        locations,
        f"""
        archive_sessions = true
        [models.embedding]
        source = "owner/embed"
        file = "embed.gguf"
        [models.extraction]
        source = "owner/extract"
        file = "extract.gguf"
        [server]
        host = "0.0.0.0"
        port = 8000
        [retrieval]
        max_results = 5
        min_score = 0
        [compaction]
        interval_minutes = 60
        purge_after_days = 30
        [logging]
        directory = "{directory}"
        level = "debug"
        max_size_mb = 1
        keep_days = 2
        """,
    )
    assert settings == Settings(
        embedding_model=ModelChoice(source="owner/embed", file="embed.gguf"),
        extraction_model=ModelChoice(source="owner/extract", file="extract.gguf"),
        server=ServerSettings(host="0.0.0.0", port=8000),
        archive_sessions=True,
        retrieval=RetrievalSettings(max_results=5, min_score=0),
        compaction=CompactionSettings(interval_minutes=60, purge_after_days=30),
        logging=LoggingSettings(
            directory=directory,
            level=ActivityLevel.DEBUG,
            max_size_mb=1,
            keep_days=2,
        ),
    )
    assert settings.logging.level is ActivityLevel.DEBUG


@pytest.mark.parametrize("name", ["embedding", "extraction"])
def test_one_model_choice_leaves_the_other_at_its_default(
    locations: Locations, name: str
) -> None:
    settings = _load(
        locations, f'[models.{name}]\nsource = "owner/model"\nfile = "m.gguf"\n'
    )
    chosen = ModelChoice(source="owner/model", file="m.gguf")
    assert settings.embedding_model == (chosen if name == "embedding" else EMBEDDING)
    assert settings.extraction_model == (chosen if name == "extraction" else EXTRACTION)


def test_a_file_without_archiving_or_purging_leaves_both_off(
    locations: Locations,
) -> None:
    settings = _load(
        locations, "[server]\nport = 8000\n[compaction]\ninterval_minutes = 5\n"
    )
    assert settings.archive_sessions is False
    assert settings.compaction.purge_after_days is None


def test_retrieval_limits_default_to_twenty_and_no_threshold(
    locations: Locations,
) -> None:
    retrieval = load_settings(locations).retrieval
    assert (retrieval.max_results, retrieval.min_score) == (20, None)


def test_retrieval_limits_in_the_file_are_returned(locations: Locations) -> None:
    retrieval = _load(
        locations, "[retrieval]\nmax_results = 3\nmin_score = 0.5\n"
    ).retrieval
    assert (retrieval.max_results, retrieval.min_score) == (3, 0.5)


@pytest.mark.parametrize(
    ("content", "name"),
    [
        ("private = 1", "private"),
        ("[private]", "private"),
        ("[models.private]", "models.private"),
        ('[models.embedding]\nsource="a"\nfile="b"\nx=1', "models.embedding.x"),
        ("[server]\nprivate = 1", "server.private"),
        ("[server.private]", "server.private"),
        ("[retrieval]\nprivate = 1", "retrieval.private"),
        ("[compaction]\nprivate = 1", "compaction.private"),
        ("[logging]\nprivate = 1", "logging.private"),
    ],
)
def test_an_unknown_table_or_key_fails_naming_it(
    locations: Locations, content: str, name: str
) -> None:
    _write(locations, content)
    assert _rejection(locations) == f"{name} is not a recognised setting"


@pytest.mark.parametrize(
    ("content", "name"),
    [
        ('models = "private"', "models"),
        ('server = "private"', "server"),
        ("retrieval = 1", "retrieval"),
        ("compaction = []", "compaction"),
        ("[[logging]]", "logging"),
        ('[models]\nembedding = "private"', "models.embedding"),
        ("[archive_sessions]", "archive_sessions"),
        ("[server.port]", "server.port"),
        ('archive_sessions = "private"', "archive_sessions"),
        ('[server]\nhost = ""', "server.host"),
        ('[server]\nhost = "private\\u0000"', "server.host"),
        ('[server]\nport = "private"', "server.port"),
        ("[server]\nport = 70000", "server.port"),
        ("[retrieval]\nmax_results = 0", "retrieval.max_results"),
        ("[retrieval]\nmin_score = nan", "retrieval.min_score"),
        ("[compaction]\ninterval_minutes = true", "compaction.interval_minutes"),
        ("[compaction]\npurge_after_days = 0", "compaction.purge_after_days"),
        ('[logging]\ndirectory = "~/private"', "logging.directory"),
        ('[logging]\ndirectory = "private"', "logging.directory"),
        ('[logging]\nlevel = "private"', "logging.level"),
        ('[logging]\nlevel = "INFO"', "logging.level"),
        ("[logging.level]", "logging.level"),
        ("[logging]\nmax_size_mb = 1.5", "logging.max_size_mb"),
        ("[logging]\nkeep_days = 0", "logging.keep_days"),
        ('[models.embedding]\nsource = ""\nfile = "f"', "models.embedding.source"),
        ('[models.extraction]\nsource = "s"\nfile = 1', "models.extraction.file"),
    ],
)
def test_a_malformed_value_fails_naming_the_setting_without_it(
    locations: Locations, content: str, name: str
) -> None:
    _write(locations, content)
    message = _rejection(locations)
    assert message.startswith(f"{name} "), message
    assert "private" not in message


@pytest.mark.parametrize(
    ("content", "missing"),
    [
        ('[models.embedding]\nsource = "s"', "models.embedding.file"),
        ('[models.extraction]\nfile = "f"', "models.extraction.source"),
        ("[models.embedding]", "models.embedding.source"),
    ],
)
def test_half_a_model_choice_fails_naming_the_missing_setting(
    locations: Locations, content: str, missing: str
) -> None:
    _write(locations, content)
    assert _rejection(locations) == f"{missing} is missing"


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b'a = "\xff"', "is not UTF-8"),
        (b"[server]\nport = private", "is not valid TOML: "),
        (b"a = " + b"1" * 5000, "is not valid TOML"),
        (b"a = " + b"[" * 100_000, "is not valid TOML"),
    ],
)
def test_a_malformed_file_fails_naming_it(
    locations: Locations, content: bytes, reason: str
) -> None:
    _write(locations, content)
    message = _rejection(locations)
    assert message.startswith(reason), message
    assert "private" not in message


def test_a_syntax_error_gives_its_line_and_column(locations: Locations) -> None:
    _write(locations, "[server]\nport = private")
    assert "line 2, column 8" in _rejection(locations)


def test_a_file_that_cannot_be_read_fails(locations: Locations) -> None:
    Path(locations.config_file).mkdir(parents=True)
    assert _rejection(locations).startswith("cannot be read: ")


def test_a_file_without_permission_to_read_it_never_gives_defaults(
    locations: Locations, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Simulated, since a privileged user can read a file whatever its mode.
    def denied(path: Path) -> bytes:
        raise PermissionError(13, "Permission denied", str(path))

    _write(locations, "[server]\nport = 8000\n")
    monkeypatch.setattr(Path, "read_bytes", denied)
    assert _rejection(locations) == "cannot be read: Permission denied"


def test_a_byte_order_mark_at_the_start_is_accepted(locations: Locations) -> None:
    settings = _load(locations, b"\xef\xbb\xbf[server]\nport = 8000\n")
    assert settings.server.port == 8000
