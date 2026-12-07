"""The pins of local models: entries, the manifest and the shipped file."""

from collections.abc import Callable
from dataclasses import FrozenInstanceError, replace
from typing import Any

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry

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


@pytest.mark.parametrize("value", ["", "   ", "abc def", "abc\n", "\tabc", "a\0b"])
def test_a_blank_or_spaced_revision_is_refused(value: str) -> None:
    assert_invalid_configuration("revision", lambda: replace(ENTRY, revision=value))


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
