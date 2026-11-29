"""The shared definition checks."""

from collections.abc import Callable

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import (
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
        (require_position, 0),
        (require_position, 12),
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
    "path",
    ["src", "src/agent_pfc/core", ".github", "a..b/c.d", "my docs/ /x", "src/c:d"],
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
