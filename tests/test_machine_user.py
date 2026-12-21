"""The machine-user provider: the system user as detected, never guessed."""

import os
import sys
from collections.abc import Callable
from typing import Any

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.users import UserId, UserLink, UserProvider
from agent_pfc.core.machine_user.provider import MachineUserProvider
from agent_pfc.core.machine_user.system import system_user, windows_account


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


class Account:
    def __init__(self, name: str) -> None:
        self.pw_name = name


@pytest.mark.skipif(sys.platform == "win32", reason="reads the POSIX account records")
def test_the_system_lookup_reads_the_account_records_not_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import pwd

    asked: list[int] = []

    def getpwuid(uid: int) -> Account:
        asked.append(uid)
        return Account("Recorded")

    monkeypatch.setattr(pwd, "getpwuid", getpwuid)
    for variable in ("LOGNAME", "USER", "LNAME", "USERNAME"):
        monkeypatch.setenv(variable, "spoofed")
    assert system_user() == "Recorded"
    assert asked == [os.geteuid()]
    assert MachineUserProvider().current_link().machine == UserId("Recorded")


@pytest.mark.skipif(sys.platform == "win32", reason="reads the POSIX account records")
def test_the_system_lookup_fails_when_the_account_has_no_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import pwd

    def getpwuid(uid: int) -> Account:
        raise KeyError(f"getpwuid(): uid not found: {uid}")

    monkeypatch.setattr(pwd, "getpwuid", getpwuid)
    monkeypatch.setenv("USER", "spoofed")
    with pytest.raises(Failure) as raised:
        MachineUserProvider().current_link()
    assert raised.value.kind is FailureKind.UNAVAILABLE
    assert "spoofed" not in raised.value.message


class FakeWindowsApi:
    """GetUserNameExW as the Windows documentation describes it."""

    def __init__(self, name: str, works: bool = True) -> None:
        self.name = name
        self.works = works
        self.calls: list[tuple[int, bool]] = []

    def __call__(self, name_format: int, buffer: Any, size: Any) -> bool:
        self.calls.append((name_format, buffer is None))
        if not self.works:
            return False
        if buffer is None:
            # Too small a buffer: the size needed comes back with the null.
            size.contents.value = len(self.name) + 1
            return False
        if size.contents.value < len(self.name) + 1:
            return False
        buffer.value = self.name
        size.contents.value = len(self.name)
        return True


def test_the_windows_account_is_asked_for_in_the_domain_name_form_in_two_calls() -> (
    None
):
    api = FakeWindowsApi("CORP\\Alice")
    assert windows_account(api) == "CORP\\Alice"
    # Format 2 is DOMAIN\name; the first call has no buffer, the second has one.
    assert api.calls == [(2, True), (2, False)]


def test_a_windows_call_that_gives_no_name_is_an_error_not_a_guess() -> None:
    with pytest.raises(OSError):
        windows_account(FakeWindowsApi("CORP\\Alice", works=False))
    # The error reaches the provider as unavailable.
    provider = MachineUserProvider(lambda: windows_account(FakeWindowsApi("", False)))
    with pytest.raises(Failure) as raised:
        provider.current_link()
    assert raised.value.kind is FailureKind.UNAVAILABLE
