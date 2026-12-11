"""The contract version and when two sides can talk."""

import dataclasses

import pytest

from agent_pfc.core.common.contract_version import ContractVersion
from agent_pfc.core.common.failures import Failure, FailureKind


def test_different_majors_are_incompatible_whichever_side_is_newer() -> None:
    older = ContractVersion(major=1, minor=4)
    newer = ContractVersion(major=2, minor=0)
    assert not older.compatible_with(newer)
    assert not newer.compatible_with(older)
    # Equal majors are what the rule needs, so the same pair with equal majors works.
    assert ContractVersion(major=2, minor=4).compatible_with(newer)


def test_a_lower_sender_minor_is_compatible_and_a_higher_one_is_not() -> None:
    receiver = ContractVersion(major=1, minor=3)
    assert receiver.compatible_with(ContractVersion(major=1, minor=3))
    assert receiver.compatible_with(ContractVersion(major=1, minor=1))
    higher = ContractVersion(major=1, minor=4)
    assert not receiver.compatible_with(higher)
    with pytest.raises(Failure) as raised:
        receiver.require_compatible(higher)
    assert raised.value.kind is FailureKind.INCOMPATIBLE_VERSION
    # The failure names both versions.
    assert "1.3" in raised.value.message
    assert "1.4" in raised.value.message
    receiver.require_compatible(ContractVersion(major=1, minor=0))


@pytest.mark.parametrize(
    ("field", "value"),
    [("major", -1), ("major", True), ("minor", 1.5), ("minor", None), ("minor", "2")],
)
def test_a_version_refuses_a_number_that_is_not_whole(
    field: str, value: object
) -> None:
    values: dict[str, object] = {"major": 1, "minor": 0} | {field: value}
    with pytest.raises(Failure) as raised:
        ContractVersion(**values)  # type: ignore[arg-type]
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert field in raised.value.message


def test_a_version_is_frozen_and_prints_as_major_dot_minor() -> None:
    version = ContractVersion(major=3, minor=2)
    assert str(version) == "3.2"
    with pytest.raises(dataclasses.FrozenInstanceError):
        version.minor = 5  # type: ignore[misc]


def test_a_version_number_is_bounded_so_a_hostile_one_cannot_break_a_message() -> None:
    biggest = 2**31 - 1
    assert str(ContractVersion(major=biggest, minor=biggest)) == f"{biggest}.{biggest}"
    for number in (biggest + 1, 10**5000):
        for field in ("major", "minor"):
            with pytest.raises(Failure) as raised:
                ContractVersion(**{"major": 1, "minor": 0, field: number})
            assert raised.value.kind is FailureKind.INVALID_INPUT
            assert field in raised.value.message


def test_only_a_newer_receiver_accepts_the_other_minor() -> None:
    older = ContractVersion(major=1, minor=0)
    newer = ContractVersion(major=1, minor=1)
    assert not older.compatible_with(newer)
    assert newer.compatible_with(older)


def test_the_class_docstring_states_that_receivers_are_upgraded_first() -> None:
    text = " ".join((ContractVersion.__doc__ or "").split())
    assert "receivers are upgraded before senders" in text
    assert "older side can ignore" not in text
