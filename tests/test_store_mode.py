"""The mode of a store and its write wait."""

from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.store_mode import StoreMode, StoreSettings


@pytest.mark.parametrize(
    ("mode", "accepts"),
    [
        (StoreMode.LOCAL, True),
        (StoreMode.SERVER_PLUS_LOCAL, True),
        (StoreMode.SERVER, False),
    ],
)
def test_accepts_personal_for_each_mode(mode: StoreMode, accepts: bool) -> None:
    assert StoreSettings(mode=mode).accepts_personal is accepts
    assert [m.value for m in StoreMode] == ["local", "server", "server_plus_local"]


def test_write_wait_seconds_defaults_to_60_and_refuses_bad_values() -> None:
    assert StoreSettings(mode=StoreMode.LOCAL).write_wait_seconds == 60
    smallest = StoreSettings(mode=StoreMode.LOCAL, write_wait_seconds=1)
    assert smallest.write_wait_seconds == 1
    for bad in (0, -5, 1.5, 2.0, True, False, None, "60"):
        arguments: dict[str, Any] = {"mode": StoreMode.LOCAL, "write_wait_seconds": bad}
        assert_invalid("write_wait_seconds", lambda: StoreSettings(**arguments))
    # The value is not repeated in the message.
    with pytest.raises(Exception) as caught:
        StoreSettings(mode=StoreMode.LOCAL, write_wait_seconds=-98765)
    assert "98765" not in str(caught.value)


def test_mode_must_be_a_store_mode() -> None:
    for bad in ("local", None, 1, "secret-mode"):
        arguments: dict[str, Any] = {"mode": bad}
        assert_invalid("mode", lambda: StoreSettings(**arguments))
    with pytest.raises(Exception) as caught:
        StoreSettings(mode="secret-mode")  # type: ignore[arg-type]
    assert "secret-mode" not in str(caught.value)
