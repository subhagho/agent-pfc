"""The pins of local models: entries, the manifest and the shipped file."""

from collections.abc import Callable
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from typing import Any

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry
from agent_pfc.core.common.settings import ModelChoice, ModelMode
from agent_pfc.core.config.loader import (
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_INFERENCE_MODEL,
)
from agent_pfc.core.models import packaged
from agent_pfc.core.models.manifest import ModelManifest, parse_manifest

DIGEST = "0123456789abcdef" * 4
ENTRY = ManifestEntry(
    provider="huggingface",
    model="owner/model",
    file="m.gguf",
    revision="370f27d7550e0def9b39c1f16d3fbaa13aa67728",
    sha256=DIGEST,
)


def assert_invalid_configuration(field: str, action: Callable[[], object]) -> None:
    """`action` raises an invalid_configuration failure that names `field`."""
    with pytest.raises(Failure) as raised:
        action()
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert raised.value.message.startswith(f"{field} "), raised.value.message


def test_a_valid_manifest_entry_is_accepted_and_frozen() -> None:
    assert ENTRY.file == "m.gguf"
    with pytest.raises(FrozenInstanceError):
        ENTRY.sha256 = "x"  # type: ignore[misc]


@pytest.mark.parametrize("field", ["provider", "model", "file"])
@pytest.mark.parametrize(
    "value", ["", "  ", "a:b", "../x", "/x", "a//b", "a\0b"], ids=repr
)
def test_a_name_that_breaks_the_download_rules_is_refused(
    field: str, value: str
) -> None:
    assert_invalid_configuration(field, lambda: replace(ENTRY, **{field: value}))


def test_a_provider_with_a_slash_is_refused() -> None:
    assert_invalid_configuration("provider", lambda: replace(ENTRY, provider="a/b"))


COMMIT = ENTRY.revision


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "main",
        "refs/pr/1",
        "..",
        "abc def",
        COMMIT[:7],
        COMMIT[:-1],
        COMMIT + "0",
        COMMIT.upper(),
        f" {COMMIT}",
        f"{COMMIT}\n",
        "g" * 40,
    ],
    ids=repr,
)
def test_a_revision_that_is_not_a_full_commit_hash_is_refused(value: str) -> None:
    with pytest.raises(Failure) as raised:
        replace(ENTRY, revision=value)
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert raised.value.message == (
        "revision must be 40 lowercase hexadecimal characters"
    )


def test_a_revision_that_is_not_text_is_refused() -> None:
    wrong: Any = 5
    assert_invalid_configuration("revision", lambda: replace(ENTRY, revision=wrong))


@pytest.mark.parametrize(
    "value",
    [
        "",
        DIGEST.upper(),
        f" {DIGEST}",
        f"{DIGEST} ",
        DIGEST[:-1],
        DIGEST + "0",
        "g" * 64,
    ],
)
def test_a_sha256_that_is_not_64_lowercase_hex_is_refused(value: str) -> None:
    assert_invalid_configuration("sha256", lambda: replace(ENTRY, sha256=value))


def test_a_sha256_that_is_not_text_is_refused() -> None:
    wrong: Any = 5
    assert_invalid_configuration("sha256", lambda: replace(ENTRY, sha256=wrong))


def test_a_refusal_never_repeats_the_value() -> None:
    with pytest.raises(Failure) as raised:
        replace(ENTRY, revision="secret value")
    assert "secret" not in raised.value.message


CHOICE = ModelChoice(
    mode=ModelMode.LOCAL, provider="huggingface", model="owner/model", file="m.gguf"
)


def table(**changes: str | None) -> str:
    """The TOML of one entry; a value of None leaves its key out."""
    values: dict[str, str | None] = {
        "provider": ENTRY.provider,
        "model": ENTRY.model,
        "file": ENTRY.file,
        "revision": ENTRY.revision,
        "sha256": ENTRY.sha256,
        **changes,
    }
    lines = [f'{key} = "{value}"' for key, value in values.items() if value is not None]
    return "\n".join(["[[models]]", *lines, ""])


def refused(text: str) -> str:
    """The message of the invalid_configuration failure parsing `text` raises."""
    with pytest.raises(Failure) as raised:
        parse_manifest(text)
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    return raised.value.message


def test_parse_manifest_accepts_a_valid_manifest() -> None:
    assert parse_manifest(table()).pin_for(CHOICE) == ENTRY


@pytest.mark.parametrize("text", ["", "# nothing yet\n", "models = []\n"])
def test_parse_manifest_accepts_an_empty_manifest(text: str) -> None:
    manifest = parse_manifest(text)
    with pytest.raises(Failure) as raised:
        manifest.pin_for(CHOICE)
    assert "not in the model manifest" in raised.value.message


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("[[models]\nsecret", "not valid TOML"),
        ("other = 1", "unknown key: other"),
        ("models = 1", "array of tables"),
        ("models = [1]", "models[0] must be a table"),
        (table(sha256=None), "models[0].sha256 is missing"),
        (table() + 'extra = "x"', "unknown key: extra"),
        (table(sha256="secret"), "models[0].sha256 "),
        (table(revision="secret value"), "models[0].revision "),
        (table(revision=""), "models[0].revision "),
        (table(revision="main"), "models[0].revision "),
        (table(provider="secret/x"), "models[0].provider "),
        (table() + table(), "twice"),
    ],
)
def test_parse_manifest_refuses_a_bad_manifest(text: str, named: str) -> None:
    message = refused(text)
    assert named in message
    assert "secret" not in message


@pytest.mark.parametrize(
    "choice",
    [
        replace(CHOICE, model="owner/other"),
        replace(CHOICE, file="other.gguf"),
        replace(CHOICE, provider="elsewhere"),
        ModelChoice(mode=ModelMode.EXTERNAL, provider="huggingface", model="owner/m"),
    ],
)
def test_pin_for_refuses_an_unlisted_choice_naming_the_model(
    choice: ModelChoice,
) -> None:
    with pytest.raises(Failure) as raised:
        ModelManifest((ENTRY,)).pin_for(choice)
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert f"{choice.provider}/{choice.model}" in raised.value.message


@pytest.mark.parametrize("content", [None, b"[[models]", b"\xff\xfe"])
def test_load_packaged_manifest_refuses_a_missing_or_invalid_resource(
    content: bytes | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if content is not None:
        (tmp_path / "manifest.toml").write_bytes(content)
    monkeypatch.setattr(packaged, "files", lambda package: tmp_path)
    with pytest.raises(Failure) as raised:
        packaged.load_packaged_manifest()
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION


@pytest.mark.parametrize("choice", [DEFAULT_EMBEDDING_MODEL, DEFAULT_INFERENCE_MODEL])
def test_the_shipped_manifest_lists_a_default_model(choice: ModelChoice) -> None:
    pin = packaged.load_packaged_manifest().pin_for(choice)
    assert (pin.provider, pin.model, pin.file) == (
        choice.provider,
        choice.model,
        choice.file,
    )
