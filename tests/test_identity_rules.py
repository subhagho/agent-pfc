"""How registering and removing folders change projects, and where things are."""

from collections.abc import Callable

import pytest
from project_builders import folder, project, reg

from agent_pfc.core.common.entries import ProjectId
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.identity import RegisterOutcome, RemoveOutcome
from agent_pfc.core.common.projects import Project, Registration
from agent_pfc.core.identity.rules import register, remove

NEW = ProjectId("new")


def assert_registered(
    known: list[Project],
    registration: Registration,
    outcome: RegisterOutcome,
    expected: Project,
) -> None:
    """Registering gives `expected` with `outcome` and changes no argument."""
    before = list(known)
    result = register(known, registration, NEW)
    assert (result.outcome, result.project) == (outcome, expected)
    assert known == before


def assert_refused(starts: str, action: Callable[[], object]) -> None:
    """An invalid_input failure that repeats no path or ID."""
    with pytest.raises(Failure) as raised:
        action()
    assert raised.value.kind is FailureKind.INVALID_INPUT
    message = raised.value.message
    assert message.startswith(f"{starts} "), message
    for secret in (folder(""), "repos", "id-x", "id-y"):
        assert secret not in message


@pytest.mark.parametrize(
    ("known", "registration"),
    [
        ([], reg("a")),
        ([], reg("a", "id-x")),
        # Another folder and another ID are no match.
        ([project("1", reg("b", "id-y"))], reg("a", "id-x")),
        # An inactive project under another ID is left alone.
        ([project("1", reg("a", "id-y"), active=False)], reg("a", "id-x")),
    ],
)
def test_an_unmatched_registration_creates_a_project(
    known: list[Project], registration: Registration
) -> None:
    assert_registered(
        known, registration, RegisterOutcome.CREATED, project("new", registration)
    )


@pytest.mark.parametrize(
    ("held", "registration"),
    [
        (reg("a"), reg("a")),
        (reg("a", "id-x"), reg("a", "id-x")),
        # Registering without an ID keeps the one held.
        (reg("a", "id-x"), reg("a")),
        # The platform compares paths, so a trailing separator is no change.
        (reg("a"), Registration(path=folder("a") + "/")),
    ],
)
def test_a_folder_already_held_is_unchanged(
    held: Registration, registration: Registration
) -> None:
    current = project("1", held)
    assert_registered([current], registration, RegisterOutcome.UNCHANGED, current)


def test_an_unused_id_is_attached_to_a_folder_held_by_path_alone() -> None:
    assert_registered(
        [project("1", reg("a"))],
        reg("a", "id-x"),
        RegisterOutcome.UPDATED,
        project("1", reg("a", "id-x")),
    )


@pytest.mark.parametrize(
    "known",
    [
        # A different ID from the one held.
        [project("1", reg("a", "id-y"))],
        # The same, when the stated ID belongs elsewhere.
        [project("1", reg("a", "id-y")), project("2", reg("b", "id-x"))],
        # Held by path alone while another project uses the ID, active or not.
        [project("1", reg("a")), project("2", reg("b", "id-x"))],
        [project("1", reg("a")), project("2", reg("b", "id-x"), active=False)],
        # An inactive holder does not hide the active one.
        [
            project("2", reg("a", "id-x"), active=False),
            project("1", reg("a", "id-y")),
        ],
    ],
)
def test_a_conflicting_registration_is_refused(known: list[Project]) -> None:
    before = list(known)
    assert_refused("repo_id", lambda: register(known, reg("a", "id-x"), NEW))
    with pytest.raises(Failure, match="overwrite.*remove"):
        register(known, reg("a", "id-x"), NEW)
    assert known == before


@pytest.mark.parametrize(
    "others",
    [
        [],
        # An inactive holder of the folder does not take it from the ID's project.
        [project("2", reg("b"), active=False)],
    ],
)
def test_an_active_project_using_the_id_gains_the_folder(
    others: list[Project],
) -> None:
    assert_registered(
        [project("1", reg("a", "id-x")), *others],
        reg("b", "id-x"),
        RegisterOutcome.UPDATED,
        project("1", reg("a", "id-x"), reg("b", "id-x")),
    )


@pytest.mark.parametrize("name", ["a", "b"])
def test_an_inactive_project_using_the_id_is_reactivated_with_this_folder_only(
    name: str,
) -> None:
    assert_registered(
        [project("1", reg("a", "id-x"), active=False)],
        reg(name, "id-x"),
        RegisterOutcome.REACTIVATED,
        project("1", reg(name, "id-x")),
    )


def test_an_unused_id_reactivates_the_path_only_holder_among_inactive_ones() -> None:
    known = [
        project("1", reg("a", "id-y"), active=False),
        project("2", reg("a"), active=False),
    ]
    assert_registered(
        known,
        reg("a", "id-x"),
        RegisterOutcome.REACTIVATED,
        project("2", reg("a", "id-x")),
    )


@pytest.mark.parametrize(
    ("known", "expected"),
    [
        # The one holder, by path alone or with an ID, which it keeps.
        ([project("1", reg("a"), active=False)], project("1", reg("a"))),
        (
            [project("1", reg("a", "id-x"), active=False)],
            project("1", reg("a", "id-x")),
        ),
        # The path-only holder is preferred.
        (
            [
                project("1", reg("a", "id-x"), active=False),
                project("2", reg("a"), active=False),
                project("3", reg("a", "id-y"), active=False),
            ],
            project("2", reg("a")),
        ),
    ],
)
def test_without_an_id_an_inactive_holder_is_reactivated(
    known: list[Project], expected: Project
) -> None:
    assert_registered(known, reg("a"), RegisterOutcome.REACTIVATED, expected)


@pytest.mark.parametrize("ids", [("id-x", "id-y"), (None, None)])
def test_without_an_id_several_inactive_holders_are_refused(
    ids: tuple[str | None, str | None],
) -> None:
    known = [
        project(str(number), reg("a", repo_id), active=False)
        for number, repo_id in enumerate(ids)
    ]
    before = list(known)
    assert_refused("repo_id", lambda: register(known, reg("a"), NEW))
    assert known == before


def test_a_reused_new_id_is_refused_only_when_a_project_is_created() -> None:
    known = [project("new", reg("a"))]
    assert_refused("new_id", lambda: register(known, reg("b"), NEW))
    assert register(known, reg("a"), NEW).outcome is RegisterOutcome.UNCHANGED


def test_a_repeated_registration_is_unchanged() -> None:
    first = register([], reg("a", "id-x"), NEW)
    again = register([first.project], reg("a", "id-x"), ProjectId("other"))
    assert (again.outcome, again.project) == (
        RegisterOutcome.UNCHANGED,
        first.project,
    )


@pytest.mark.parametrize("repo_id", [None, "id-x"])
def test_removing_one_of_several_folders_keeps_the_project_active(
    repo_id: str | None,
) -> None:
    known = [project("1", reg("a", "id-x"), reg("b", "id-x"))]
    before = list(known)
    result = remove(known, reg("a", repo_id))
    assert result.outcome is RemoveOutcome.REMOVED
    assert result.project == project("1", reg("b", "id-x"))
    assert known == before


@pytest.mark.parametrize(
    ("held", "repo_id"),
    [("id-x", None), ("id-x", "id-x"), (None, None)],
)
def test_removing_the_last_folder_marks_the_project_inactive_and_keeps_it(
    held: str | None, repo_id: str | None
) -> None:
    known = [project("1", reg("a", held))]
    before = list(known)
    result = remove(known, reg("a", repo_id))
    assert result.outcome is RemoveOutcome.REMOVED
    assert result.project == project("1", reg("a", held), active=False)
    assert known == before


@pytest.mark.parametrize(
    "known",
    [
        [],
        [project("1", reg("b", "id-x"))],
        [project("1", reg("a", "id-y"), active=False)],
    ],
)
def test_removing_an_unheld_folder_is_unchanged_whatever_id_is_stated(
    known: list[Project],
) -> None:
    for repo_id in (None, "id-x"):
        result = remove(known, reg("a", repo_id))
        assert (result.outcome, result.project) == (RemoveOutcome.UNCHANGED, None)


@pytest.mark.parametrize("held", ["id-y", None])
def test_removing_with_a_differing_id_is_refused(held: str | None) -> None:
    known = [project("1", reg("a", held))]
    before = list(known)
    assert_refused("repo_id", lambda: remove(known, reg("a", "id-x")))
    assert known == before


def test_a_removed_id_registered_from_another_path_is_the_same_project() -> None:
    created = register([], reg("a", "id-x"), NEW).project
    gone = remove([created], reg("a")).project
    assert gone is not None
    again = register([gone], reg("moved", "id-x"), ProjectId("other"))
    assert again.outcome is RegisterOutcome.REACTIVATED
    assert again.project == project("new", reg("moved", "id-x"))


def test_a_removed_path_only_repository_registered_again_is_the_same_project() -> None:
    created = register([], reg("a"), NEW).project
    gone = remove([created], reg("a")).project
    assert gone is not None
    again = register([gone], reg("a"), ProjectId("other"))
    assert again.outcome is RegisterOutcome.REACTIVATED
    assert again.project == created


def test_a_used_id_takes_the_folder_from_an_inactive_path_only_project() -> None:
    known = [
        project("1", reg("a"), active=False),
        project("2", reg("b", "id-x")),
    ]
    assert_registered(
        known,
        reg("a", "id-x"),
        RegisterOutcome.UPDATED,
        project("2", reg("b", "id-x"), reg("a", "id-x")),
    )
