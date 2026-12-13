"""Loading the settings file."""

import tomllib
from pathlib import Path

import pytest

from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.locations import Locations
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
from agent_pfc.core.config.loader import load_settings
from agent_pfc.core.locations.layout import locate

EMBEDDING = ModelChoice(
    mode=ModelMode.LOCAL,
    provider="huggingface",
    model="Qwen/Qwen3-Embedding-0.6B-GGUF",
    file="Qwen3-Embedding-0.6B-Q8_0.gguf",
)
INFERENCE = ModelChoice(
    mode=ModelMode.LOCAL,
    provider="huggingface",
    model="google/gemma-4-E2B-it-qat-q4_0-gguf",
    file="gemma-4-E2B_q4_0-it.gguf",
)
EXTERNAL = ModelChoice(
    mode=ModelMode.EXTERNAL, provider="anthropic", model="claude-haiku-5-5"
)
EXTERNAL_TABLE = 'mode = "external"\nprovider = "anthropic"\n' + (
    'model = "claude-haiku-5-5"\n'
)
LOCAL_TABLE = 'mode = "local"\nprovider = "p"\nmodel = "owner/m"\nfile = "m.gguf"\n'
LOCAL = ModelChoice(mode=ModelMode.LOCAL, provider="p", model="owner/m", file="m.gguf")


@pytest.fixture
def locations(tmp_path: Path) -> Locations:
    return locate(tmp_path / "home", tmp_path / "temp")


def _defaults(locations: Locations) -> Settings:
    return Settings(
        embedding_model=EMBEDDING,
        inference_model=INFERENCE,
        send_history=False,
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
        mode = "local"
        provider = "huggingface"
        model = "owner/embed"
        file = "embed.gguf"
        [models.inference]
        mode = "external"
        provider = "anthropic"
        model = "claude-haiku-5-5"
        send_history = true
        [server]
        host = "0.0.0.0"
        port = 8000
        [retrieval]
        candidates = 30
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
        embedding_model=ModelChoice(
            mode=ModelMode.LOCAL,
            provider="huggingface",
            model="owner/embed",
            file="embed.gguf",
        ),
        inference_model=EXTERNAL,
        send_history=True,
        server=ServerSettings(host="0.0.0.0", port=8000),
        archive_sessions=True,
        retrieval=RetrievalSettings(candidates=30, max_results=5, min_score=0),
        compaction=CompactionSettings(interval_minutes=60, purge_after_days=30),
        logging=LoggingSettings(
            directory=directory,
            level=ActivityLevel.DEBUG,
            max_size_mb=1,
            keep_days=2,
        ),
    )
    assert settings.logging.level is ActivityLevel.DEBUG


@pytest.mark.parametrize("content", ["", "[server]\nport = 8000\n", "[models]\n"])
def test_no_model_settings_give_the_local_defaults_and_no_history(
    locations: Locations, content: str
) -> None:
    settings = _load(locations, content)
    assert (settings.inference_model, settings.embedding_model) == (
        INFERENCE,
        EMBEDDING,
    )
    assert settings.send_history is False


def test_external_inference_leaves_embedding_at_its_default(
    locations: Locations,
) -> None:
    settings = _load(locations, f"[models.inference]\n{EXTERNAL_TABLE}")
    assert settings.inference_model == EXTERNAL
    assert settings.embedding_model == EMBEDDING
    assert settings.send_history is False


@pytest.mark.parametrize(
    ("table", "chosen"),
    [
        (LOCAL_TABLE, LOCAL),
        # An external embedding model is as good as a local one.
        (EXTERNAL_TABLE, EXTERNAL),
    ],
)
def test_setting_only_embedding_leaves_inference_unaffected(
    locations: Locations, table: str, chosen: ModelChoice
) -> None:
    settings = _load(locations, f"[models.embedding]\n{table}")
    assert settings.embedding_model == chosen
    assert settings.inference_model == INFERENCE
    assert settings.send_history is False


@pytest.mark.parametrize("allowed", [True, False])
@pytest.mark.parametrize(
    ("table", "chosen"),
    [("", INFERENCE), (LOCAL_TABLE, LOCAL), (EXTERNAL_TABLE, EXTERNAL)],
)
def test_sending_history_is_reported_as_set_alone_or_with_a_choice(
    locations: Locations, table: str, chosen: ModelChoice, allowed: bool
) -> None:
    flag = "true" if allowed else "false"
    settings = _load(locations, f"[models.inference]\n{table}send_history = {flag}\n")
    assert settings.send_history is allowed
    assert settings.inference_model == chosen
    assert settings.embedding_model == EMBEDDING


def _table_with(name: str, value: str | None, base: str = LOCAL_TABLE) -> str:
    """An inference table of `base`, with one setting replaced or left out."""
    lines = [line for line in base.splitlines() if not line.startswith(f"{name} =")]
    if value is not None:
        lines.append(f"{name} = {value}")
    return "[models.inference]\n" + "\n".join(lines) + "\n"


@pytest.mark.parametrize(
    ("content", "name"),
    [
        (_table_with("mode", '"private"'), "mode"),
        (_table_with("mode", '"Local"'), "mode"),
        (_table_with("mode", "1"), "mode"),
        (_table_with("provider", '""'), "provider"),
        (_table_with("provider", "1"), "provider"),
        (_table_with("model", '" "'), "model"),
        (_table_with("model", '"/private/model"'), "model"),
        (_table_with("model", '"private/../model"'), "model"),
        (_table_with("file", '"../private.gguf"'), "file"),
        (_table_with("file", '"/private.gguf"'), "file"),
        (_table_with("file", '"c:/private.gguf"'), "file"),
        (_table_with("file", '"sub/d:private"'), "file"),
        (_table_with("model", '"owner/d:private"'), "model"),
        (_table_with("provider", '"../private"'), "provider"),
        (_table_with("file", "1"), "file"),
        (_table_with("file", None), "file"),
        (_table_with("file", '"private.gguf"', EXTERNAL_TABLE), "file"),
        (_table_with("send_history", '"private"'), "send_history"),
        (_table_with("send_history", "1"), "send_history"),
        ('[models.inference]\nsend_history = "true"', "send_history"),
    ],
)
def test_a_bad_model_setting_is_refused_naming_it_and_no_value(
    locations: Locations, content: str, name: str
) -> None:
    _write(locations, content)
    message = _rejection(locations)
    assert message.startswith(f"models.inference.{name} "), message
    assert "private" not in message


@pytest.mark.parametrize(
    ("content", "missing"),
    [
        (_table_with("mode", None), "models.inference.mode"),
        (_table_with("provider", None), "models.inference.provider"),
        (_table_with("model", None), "models.inference.model"),
        ("[models.inference]", "models.inference.mode"),
        ('[models.inference]\nfile = "f"', "models.inference.mode"),
        # The flag does not complete a choice.
        (
            '[models.inference]\nmode = "local"\nsend_history = true',
            "models.inference.provider",
        ),
        ("[models.embedding]", "models.embedding.mode"),
        ('[models.embedding]\nmode = "external"', "models.embedding.provider"),
    ],
)
def test_a_partial_model_choice_is_refused_naming_the_missing_setting(
    locations: Locations, content: str, missing: str
) -> None:
    _write(locations, content)
    assert _rejection(locations) == f"{missing} is missing"


@pytest.mark.parametrize(
    ("content", "name"),
    [
        (
            f"[models.embedding]\n{LOCAL_TABLE}send_history = true",
            "models.embedding.send_history",
        ),
        ("[models.embedding]\nsend_history = true", "models.embedding.send_history"),
        ("[models]\nsend_history = true", "models.send_history"),
        ("send_history = true", "send_history"),
        (_table_with("source", '"private"'), "models.inference.source"),
        ('[models.embedding]\nsource = "private"', "models.embedding.source"),
    ],
)
def test_a_misplaced_or_old_model_setting_is_refused_as_unknown(
    locations: Locations, content: str, name: str
) -> None:
    _write(locations, content)
    assert _rejection(locations) == f"{name} is not a recognised setting"


@pytest.mark.parametrize(
    "content",
    [
        '[models.extraction]\nsource = "private"\nfile = "private"',
        f"[models.extraction]\n{LOCAL_TABLE}",
        "[models.extraction]",
    ],
)
def test_the_earlier_extraction_table_is_refused_as_unknown(
    locations: Locations, content: str
) -> None:
    _write(locations, content)
    assert _rejection(locations) == "models.extraction is not a recognised setting"


def test_a_file_without_archiving_or_purging_leaves_both_off(
    locations: Locations,
) -> None:
    settings = _load(
        locations, "[server]\nport = 8000\n[compaction]\ninterval_minutes = 5\n"
    )
    assert settings.archive_sessions is False
    assert settings.compaction.purge_after_days is None


def test_retrieval_limits_default_to_twenty_and_five_and_no_threshold(
    locations: Locations,
) -> None:
    retrieval = load_settings(locations).retrieval
    assert (retrieval.candidates, retrieval.max_results, retrieval.min_score) == (
        20,
        5,
        None,
    )


def test_retrieval_limits_in_the_file_are_returned(locations: Locations) -> None:
    retrieval = _load(
        locations,
        "[retrieval]\ncandidates = 9\nmax_results = 3\nmin_score = 0.5\n",
    ).retrieval
    assert (retrieval.candidates, retrieval.max_results, retrieval.min_score) == (
        9,
        3,
        0.5,
    )


def test_a_result_limit_above_the_default_fetch_limit_is_refused(
    locations: Locations,
) -> None:
    _write(locations, "[retrieval]\nmax_results = 21\n")
    message = _rejection(locations)
    assert message.startswith("retrieval.candidates "), message
    assert "21" not in message


@pytest.mark.parametrize(
    ("content", "name"),
    [
        ("private = 1", "private"),
        ("[private]", "private"),
        ("[models.private]", "models.private"),
        (f"[models.embedding]\n{LOCAL_TABLE}x=1", "models.embedding.x"),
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
        ('[models]\ninference = "private"', "models.inference"),
        ("[archive_sessions]", "archive_sessions"),
        ("[server.port]", "server.port"),
        ('archive_sessions = "private"', "archive_sessions"),
        ('[server]\nhost = ""', "server.host"),
        ('[server]\nhost = "private\\u0000"', "server.host"),
        ('[server]\nport = "private"', "server.port"),
        ("[server]\nport = 70000", "server.port"),
        ("[retrieval]\nmax_results = 0", "retrieval.max_results"),
        ("[retrieval]\ncandidates = 0", "retrieval.candidates"),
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


def test_load_settings_reads_the_client_table_and_refuses_unknown_names(
    locations: Locations,
) -> None:
    assert load_settings(locations).client == ClientSettings()
    table = "[client]\nconnect_timeout_seconds = 5\nrequest_timeout_seconds = 60.5\n"
    client = _load(locations, table).client
    assert (client.connect_timeout_seconds, client.request_timeout_seconds) == (5, 60.5)


@pytest.mark.parametrize(
    ("content", "setting"),
    [
        ("[client]\ntimeout = 5\n", "client.timeout"),
        ("[client]\nconnect_timeout_seconds = 0\n", "client.connect_timeout_seconds"),
        ("[client]\nrequest_timeout_seconds = 4000\n", "client.request_timeout"),
        ("[client]\nrequest_timeout_seconds = true\n", "client.request_timeout"),
        ("[client]\nconnect_timeout_seconds = nan\n", "client.connect_timeout"),
        ("client = 5\n", "client"),
        ("other = 5\n", "other"),
    ],
)
def test_a_bad_client_table_is_refused_naming_the_file_and_setting(
    locations: Locations, content: str, setting: str
) -> None:
    _write(locations, content)
    assert _rejection(locations).startswith(setting)


def test_the_readme_describes_the_client_table_and_its_defaults() -> None:
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    assert "## Client settings" in readme
    section = readme.split("## Client settings", 1)[1]
    for text in (
        "[client]",
        "connect_timeout_seconds = 2.0",
        "request_timeout_seconds = 30.0",
        "3600",
    ):
        assert text in section, text


@pytest.mark.parametrize("name", ["inference", "embedding"])
@pytest.mark.parametrize(
    ("table", "chosen"),
    [("", None), (LOCAL_TABLE, LOCAL), (EXTERNAL_TABLE, EXTERNAL)],
)
def test_a_config_file_sets_either_context_size_alone_or_with_a_model(
    locations: Locations, name: str, table: str, chosen: ModelChoice | None
) -> None:
    settings = _load(locations, f"[models.{name}]\n{table}context_tokens = 4096\n")
    assert getattr(settings, f"{name}_context_tokens") == 4096
    other = "embedding" if name == "inference" else "inference"
    assert getattr(settings, f"{other}_context_tokens") == (
        2048 if other == "embedding" else 8192
    )
    # Set alone, it keeps the default model.
    default = INFERENCE if name == "inference" else EMBEDDING
    assert getattr(settings, f"{name}_model") == (chosen or default)


@pytest.mark.parametrize("name", ["inference", "embedding"])
@pytest.mark.parametrize("value", ["511", "true", "2048.5", '"private"'])
def test_a_bad_context_size_in_the_file_names_the_setting_and_not_the_value(
    locations: Locations, name: str, value: str
) -> None:
    _write(locations, f"[models.{name}]\ncontext_tokens = {value}\n")
    message = _rejection(locations)
    assert message.startswith(f"models.{name}.context_tokens "), message
    assert "private" not in message


@pytest.mark.parametrize("name", ["inference", "embedding"])
@pytest.mark.parametrize(
    ("table", "chosen"),
    [("", None), (LOCAL_TABLE, LOCAL), (EXTERNAL_TABLE, EXTERNAL)],
)
@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        ("threads = 3\n", ComputeSettings(threads=3)),
        ("gpu_layers = 0\n", ComputeSettings(gpu_layers=0)),
        ("threads = 1\ngpu_layers = 20\n", ComputeSettings(threads=1, gpu_layers=20)),
    ],
)
def test_threads_and_gpu_layers_of_each_model(
    locations: Locations,
    name: str,
    table: str,
    chosen: ModelChoice | None,
    lines: str,
    expected: ComputeSettings,
) -> None:
    settings = _load(locations, f"[models.{name}]\n{table}{lines}")
    assert getattr(settings, f"{name}_compute") == expected
    other = "embedding" if name == "inference" else "inference"
    assert getattr(settings, f"{other}_compute") == ComputeSettings()
    # Set without a choice, they keep the default model.
    default = INFERENCE if name == "inference" else EMBEDDING
    assert getattr(settings, f"{name}_model") == (chosen or default)


@pytest.mark.parametrize("name", ["inference", "embedding"])
@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("threads", "0"),
        ("threads", "true"),
        ("threads", "2.5"),
        ("threads", '"private"'),
        ("threads", "4294967296"),
        ("gpu_layers", "-2"),
        ("gpu_layers", "4294967296"),
        ("gpu_layers", "false"),
        ("gpu_layers", '"private"'),
    ],
)
def test_a_bad_compute_setting_in_the_file_names_the_key_and_not_the_value(
    locations: Locations, name: str, key: str, value: str
) -> None:
    _write(locations, f"[models.{name}]\n{key} = {value}\n")
    message = _rejection(locations)
    assert message.startswith(f"models.{name}.{key} "), message
    assert "private" not in message


def test_the_readme_describes_threads_and_gpu_layers() -> None:
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    section = readme.split("## Model settings", 1)[1].split("\n## ", 1)[0]
    for text in ("threads", "gpu_layers", "half the cores", "cannot hold", "to 0"):
        assert text in section, text
    block = section.split("```toml\n", 1)[1].split("```", 1)[0]
    # What the README shows as the defaults is what an absent file gives.
    for name in ("inference", "embedding"):
        table = tomllib.loads(block)["models"][name]
        assert table["gpu_layers"] == ComputeSettings().gpu_layers
        assert "threads" not in table
