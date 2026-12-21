"""Users: ids as detected, links made only by a provider."""

import ast
from pathlib import Path

import pytest

import agent_pfc.core.common.users as users_module
from agent_pfc.core.common.users import UserId, UserLink, UserProvider
from failure_checks import assert_invalid


@pytest.mark.parametrize(
    "text", ["alice", "DOMAIN\\alice", "alice@example.org", " alice ", "Ålice"]
)
def test_user_id_keeps_text_as_detected_including_a_namespace(text: str) -> None:
    assert UserId(text).value == text


@pytest.mark.parametrize("value", ["", None, 5, b"alice", "a\nb", "a\x00b", "a\x7fb"])
def test_user_id_refuses_empty_non_text_and_control_characters_naming_user(
    value: object,
) -> None:
    assert_invalid("user", lambda: UserId(value))  # type: ignore[arg-type]


def test_user_id_refuses_text_utf_8_cannot_encode_without_quoting_it() -> None:
    assert_invalid("user", lambda: UserId("a\ud800b"))


def test_user_ids_differing_only_in_case_are_equal_and_hash_alike() -> None:
    assert UserId("Alice") == UserId("aLICE")
    assert hash(UserId("Alice")) == hash(UserId("aLICE"))
    assert len({UserId("DOMAIN\\Alice"), UserId("domain\\alice")}) == 1
    assert UserId("alice") != UserId("DOMAIN\\alice")
    assert UserId("alice") != "alice"


def test_user_id_keeps_the_original_text_when_compared_in_lower_case() -> None:
    first, second = UserId("Alice"), UserId("alice")
    assert first == second
    assert (first.value, second.value) == ("Alice", "alice")


def test_user_id_does_not_trim_so_a_padded_id_is_another_id() -> None:
    assert UserId(" alice") != UserId("alice")


def test_user_link_user_is_the_external_user_when_linked_else_the_machine_user() -> None:
    machine, external = UserId("alice"), UserId("alice@example.org")
    assert UserLink(machine=machine).user == machine
    linked = UserLink(machine=machine, external=external, provider="sso")
    assert linked.user == external
    assert linked.machine == machine


def test_user_link_refuses_an_external_user_without_a_provider_and_the_reverse() -> None:
    machine, external = UserId("alice"), UserId("alice@example.org")
    assert_invalid("provider", lambda: UserLink(machine=machine, external=external))
    assert_invalid("external", lambda: UserLink(machine=machine, provider="sso"))


def test_user_link_refuses_values_that_are_not_user_ids_or_a_blank_provider() -> None:
    machine, external = UserId("alice"), UserId("alice@example.org")
    assert_invalid("machine", lambda: UserLink(machine="alice"))  # type: ignore[arg-type]
    assert_invalid(
        "external",
        lambda: UserLink(machine=machine, external="x", provider="sso"),  # type: ignore[arg-type]
    )
    assert_invalid(
        "provider", lambda: UserLink(machine=machine, external=external, provider=" ")
    )


class LinkingProvider:
    """A provider that links the machine user to an organisation user."""

    def current_link(self) -> UserLink:
        return UserLink(
            machine=UserId("alice"),
            external=UserId("alice@example.org"),
            provider="sso",
        )


def test_a_provider_that_links_users_can_stand_in_for_the_default() -> None:
    provider = LinkingProvider()
    assert isinstance(provider, UserProvider)
    assert provider.current_link().user == UserId("alice@example.org")
    assert not isinstance(object(), UserProvider)


def test_the_users_module_imports_only_core_utils_and_names_no_product() -> None:
    path = Path(users_module.__file__)
    tree = ast.parse(path.read_text())
    imported = [
        node.module or ""
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    ] + [
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    ]
    project = [name for name in imported if name.startswith("agent_pfc")]
    # core.common.failures only names the failure type that core.utils defines.
    assert set(project) <= {"agent_pfc.core.common.failures"}
    text = path.read_text().lower()
    for product in ("insrc", "okta", "azure", "google", "github", "ldap"):
        assert product not in text
