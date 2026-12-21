"""The machine-user provider: the system user as detected, never guessed."""

from collections.abc import Callable

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.users import UserId, UserLink, UserProvider
from agent_pfc.core.machine_user.provider import MachineUserProvider


def provider_of(name: object) -> MachineUserProvider:
    return MachineUserProvider(lambda: name)  # type: ignore[arg-type, return-value]


def test_machine_user_provider_returns_the_system_user_as_detected_with_no_link() -> (
    None
):
    link = provider_of("Alice").current_link()
    assert link == UserLink(machine=UserId("Alice"))
    assert link.machine.value == "Alice"
    assert link.external is None
    assert link.provider is None
    assert link.user.value == "Alice"
    assert isinstance(provider_of("Alice"), UserProvider)


def test_machine_user_provider_keeps_a_domain_qualified_name() -> None:
    link = provider_of("CORP\\Alice").current_link()
    assert link.machine.value == "CORP\\Alice"
    assert link.user.value == "CORP\\Alice"


def test_machine_user_provider_gives_equal_ids_for_one_account_in_any_case() -> None:
    names = iter(["Alice", "ALICE", "alice"])
    provider = MachineUserProvider(lambda: next(names))
    first, second, third = (provider.current_link().user for _ in range(3))
    assert first == second == third
    assert [first.value, second.value, third.value] == ["Alice", "ALICE", "alice"]


def raising(error: Exception) -> Callable[[], str]:
    def lookup() -> str:
        raise error

    return lookup


@pytest.mark.parametrize(
    "lookup",
    [
        raising(OSError("no user")),
        raising(KeyError("uid 4242")),
        raising(ImportError("no pwd")),
        lambda: "",
        lambda: None,  # type: ignore[return-value]
        lambda: 7,  # type: ignore[return-value]
        lambda: "ali\nce",
        lambda: "ali\udcffce",
    ],
)
def test_machine_user_provider_raises_unavailable_without_a_user_name(
    lookup: Callable[[], str],
) -> None:
    with pytest.raises(Failure) as raised:
        MachineUserProvider(lookup).current_link()
    assert raised.value.kind is FailureKind.UNAVAILABLE
    assert "ali" not in raised.value.message
    assert "4242" not in raised.value.message


def test_machine_user_provider_reads_the_real_system_user_by_default() -> None:
    # The default lookup is getpass.getuser; whoever runs the test has a name.
    link = MachineUserProvider().current_link()
    assert link.external is None
    assert link.machine.value
