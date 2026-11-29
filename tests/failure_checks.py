"""The assertion tests of definitions share."""

from collections.abc import Callable

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind


def assert_invalid(field: str, action: Callable[[], object]) -> None:
    """`action` raises an invalid_input failure whose message names `field`."""
    with pytest.raises(Failure) as raised:
        action()
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message.startswith(f"{field} "), raised.value.message
