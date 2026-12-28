"""The shared definition checks."""

from collections.abc import Callable

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import (
    require_count,
    require_identifier,
    require_offset_time,
    require_position,
    require_relative_path,
    require_text,
)

Check = Callable[[str, object], object]


@pytest.mark.parametrize(
    ("check", "value"),
    [
        (require_text, "  never use SQLite for orders  "),
        (require_text, "দুই 二 \U0001f600\n\t"),
        (require_position, 0),
        (require_position, 12),
        (require_count, 1),
        (require_count, 360),
        (require_offset_time, "2026-11-27T10:15:00+05:30"),
        (require_offset_time, "2026-11-27T10:15:00.123456Z"),
    ],
)
def test_each_check_returns_an_accepted_value_unchanged(
    check: Check, value: object
) -> None:
    assert check("field", value) is value


@pytest.mark.parametrize(
    ("check", "value"),
    [
        (require_text, ""),
        (require_text, " \t\n"),
        (require_text, None),
        (require_text, b"text"),
        (require_position, -1),
        (require_position, True),
        (require_count, 0),
        (require_count, -3),
        (require_count, 1.5),
        (require_count, True),
        (require_count, None),
        (require_position, False),
        (require_position, 1.0),
        (require_position, "1"),
        (require_position, None),
        (require_offset_time, "2026-11-27T10:15:00"),
        (require_offset_time, "2026-11-27"),
        (require_offset_time, "yesterday"),
        (require_offset_time, ""),
        (require_offset_time, None),
        (require_offset_time, 0),
    ],
)
def test_each_check_rejects_an_invalid_value_naming_the_field(
    check: Check, value: object
) -> None:
    with pytest.raises(Failure) as raised:
        check("spoken_at", value)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message.startswith("spoken_at ")


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        ("secret\0", "must not contain a NUL character"),
        ("\0secret", "must not contain a NUL character"),
        ("secret\udcff", "must be text that UTF-8 can encode"),
        ("\ud800secret", "must be text that UTF-8 can encode"),
        ("secret \ud83d\ude00", "must be text that UTF-8 can encode"),
    ],
)
@pytest.mark.parametrize("check", [require_text, require_relative_path])
def test_text_that_cannot_be_kept_is_rejected_without_repeating_it(
    check: Check, value: str, reason: str
) -> None:
    with pytest.raises(Failure) as raised:
        check("module_path", value)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message == f"module_path {reason}"
    # A traceback shows no chained error that would quote the value.
    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None or raised.value.__suppress_context__


@pytest.mark.parametrize(
    "path",
    ["src", "src/agent_pfc/core", ".github", "a..b/c.d", "my docs/x y", "src/c:d"],
)
def test_relative_path_is_accepted_unchanged(path: str) -> None:
    assert require_relative_path("module_path", path) is path


@pytest.mark.parametrize(
    "path",
    [
        None,
        1,
        "",
        "  ",
        "/",
        "/etc/secret",
        "C:/secret",
        "c:secret",
        "src\\secret",
        "\\\\host\\secret",
        "src/\0secret",
        ".",
        "..",
        "./secret",
        "secret/..",
        "secret/../other",
        "secret/./other",
        "secret/",
        "secret//other",
    ],
)
def test_other_path_is_rejected_naming_the_field_without_repeating_it(
    path: object,
) -> None:
    with pytest.raises(Failure) as raised:
        require_relative_path("module_path", path)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message.startswith("module_path ")
    assert "secret" not in raised.value.message


@pytest.mark.parametrize(
    "value",
    [
        "a/b",
        "a\\b",
        ".",
        "..",
        "...",
        "a\nb",
        "a\tb",
        "a\x7fb",
        "a\x85b",
        " ",
        None,
        "x:y",
        "a?b",
        "a*b",
        "a<b",
        "a>b",
        'a"b',
        "a|b",
        "C:",
        "CON",
        "aux",
        "Nul.txt",
        "com1.tar.gz",
        "CONIN$",
        "conout$",
        "conin$.log",
        "COM\u00b9",
        "com\u00b2.txt",
        "LPT\u00b3",
        "lpt\u00b9.tar.gz",
        "a.",
        "a ",
        " a",
        "a\u202eb",
        "a\u2066b",
        "a\u200fb",
    ],
)
def test_require_identifier_refuses_what_is_not_one_name_everywhere(
    value: object,
) -> None:
    with pytest.raises(Failure) as raised:
        require_identifier("agent", value)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert str(raised.value).startswith("agent ")


@pytest.mark.parametrize(
    "value",
    ["claude", "claude-code", "p-1", "a.b", "sam smith", "二", "console", "com0"]
    + ["0b1f6c52-4f2e-4c53-9d0e-2f1c9a3b7e10"],
)
def test_require_identifier_returns_a_plain_name_unchanged(value: str) -> None:
    assert require_identifier("agent", value) is value


def test_the_error_of_require_identifier_does_not_repeat_the_value() -> None:
    with pytest.raises(Failure) as raised:
        require_identifier("agent", "secret:value")
    assert "secret" not in str(raised.value)


def test_the_require_text_docstring_does_not_claim_path_safety() -> None:
    assert "path" not in (require_text.__doc__ or "")


@pytest.mark.parametrize(
    "path",
    [
        "CON",
        "aux.txt",
        "src/nul/a.py",
        "com1.tar.gz",
        "Lpt9",
        "CONIN$",
        "src/conout$.log/a.py",
        "COM\u00b2",
        "src/lpt\u00b3.txt",
        "aux .txt",
        "src./a",
        "a.",
        "src /a",
        "a ",
        "src/ /a",
    ],
)
def test_reserved_and_aliasing_parts_are_refused_in_a_relative_path(
    path: str,
) -> None:
    with pytest.raises(Failure) as raised:
        require_relative_path("module_path", path)
    assert str(raised.value).startswith("module_path ")


@pytest.mark.parametrize(
    "path",
    [
        ".github",
        "src/console",
        "com0",
        "com10",
        "a b/c",
        " a",
        "auxiliary.py",
        "xCONIN$",
        "COM\u00b2x",
        "CONOUT$x.txt",
    ],
)
def test_names_that_only_resemble_reserved_ones_are_accepted(path: str) -> None:
    assert require_relative_path("module_path", path) is path


def test_the_empty_path_is_accepted_only_when_the_project_root_is_allowed() -> None:
    assert require_relative_path("paths", "", allow_project_root=True) == ""
    with pytest.raises(Failure):
        require_relative_path("paths", "")
    for value in (" ", "/", "."):
        with pytest.raises(Failure):
            require_relative_path("paths", value, allow_project_root=True)


@pytest.mark.parametrize("name", ["xCONIN$", "COM\u00b2x", "CONOUT$x.txt", "COM\u2074"])
def test_require_identifier_accepts_names_that_only_hold_a_device_name(
    name: str,
) -> None:
    assert require_identifier("agent", name) == name


def test_the_require_identifier_docstring_states_its_reason_and_its_open_risk() -> None:
    text = " ".join((require_identifier.__doc__ or "").split())
    assert "one file name on every platform" in text
    assert "No agent's own id format has been checked" in text
