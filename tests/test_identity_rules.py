"""How folders join and leave projects, and which project holds a location."""

import random
from collections.abc import Callable
from pathlib import PurePath

import pytest
from project_builders import folder, project, reg

from agent_pfc.core.common.entries import ProjectId
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.identity import RegisterOutcome, RemoveOutcome
from agent_pfc.core.common.projects import Project, Registration
from agent_pfc.core.identity.rules import locate, overwrite, register, remove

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


@pytest.mark.parametrize(
    ("known", "registration"),
    [
        ([], reg("a", "id-x")),
        ([project("1", reg("a", "id-x"))], reg("a", "id-x")),
        ([project("1", reg("a"))], reg("a", "id-x")),
        ([project("1", reg("a", "id-x"))], reg("b", "id-x")),
        ([project("1", reg("a", "id-x"), active=False)], reg("b", "id-x")),
        ([project("1", reg("a"), active=False)], reg("a", "id-x")),
    ],
)
def test_overwrite_acts_as_register_where_register_would_not_refuse(
    known: list[Project], registration: Registration
) -> None:
    before = list(known)
    expected = register(known, registration, NEW)
    result = overwrite(known, registration, NEW)
    assert (result.project, result.outcome) == (expected.project, expected.outcome)
    assert (result.earlier, result.deleted) == (None, None)
    assert known == before


# Each holder that register refuses to take folder "a" from, and the ID's project.
LOSERS = [reg("a", "id-y"), reg("a")]
OWNERS = [
    (
        project("2", reg("b", "id-x")),
        RegisterOutcome.UPDATED,
        project("2", reg("b", "id-x"), reg("a", "id-x")),
    ),
    (
        project("2", reg("b", "id-x"), active=False),
        RegisterOutcome.REACTIVATED,
        project("2", reg("a", "id-x")),
    ),
]


@pytest.mark.parametrize("held", LOSERS)
@pytest.mark.parametrize(("owner", "outcome", "received"), OWNERS)
def test_overwriting_the_only_folder_names_its_project_to_delete(
    held: Registration, owner: Project, outcome: RegisterOutcome, received: Project
) -> None:
    known = [project("1", held), owner]
    before = list(known)
    assert_refused("repo_id", lambda: register(known, reg("a", "id-x"), NEW))
    result = overwrite(known, reg("a", "id-x"), NEW)
    assert (result.project, result.outcome) == (received, outcome)
    assert (result.earlier, result.deleted) == (None, ProjectId("1"))
    assert known == before


@pytest.mark.parametrize(("owner", "outcome", "received"), OWNERS)
def test_overwriting_one_of_several_folders_returns_the_loser_without_it(
    owner: Project, outcome: RegisterOutcome, received: Project
) -> None:
    known = [project("1", reg("a", "id-y"), reg("c", "id-y")), owner]
    before = list(known)
    result = overwrite(known, reg("a", "id-x"), NEW)
    assert (result.project, result.outcome) == (received, outcome)
    assert result.earlier == project("1", reg("c", "id-y"))
    assert result.deleted is None
    assert known == before


@pytest.mark.parametrize(
    ("registrations", "earlier", "deleted"),
    [
        ((reg("a", "id-y"),), None, ProjectId("1")),
        (
            (reg("a", "id-y"), reg("c", "id-y")),
            project("1", reg("c", "id-y")),
            None,
        ),
    ],
)
def test_overwriting_with_an_unused_id_creates_the_receiving_project(
    registrations: tuple[Registration, ...],
    earlier: Project | None,
    deleted: ProjectId | None,
) -> None:
    # An inactive path-only holder of the folder is not the one that receives it.
    known = [project("1", *registrations), project("2", reg("a"), active=False)]
    result = overwrite(known, reg("a", "id-x"), NEW)
    assert result.project == project("new", reg("a", "id-x"))
    assert result.outcome is RegisterOutcome.CREATED
    assert (result.earlier, result.deleted) == (earlier, deleted)


def test_overwrite_without_an_id_is_refused_first() -> None:
    # Even where nothing conflicts and the new ID is taken.
    known = [project("new", reg("b"))]
    assert_refused("repo_id", lambda: overwrite(known, reg("a"), NEW))


def test_overwrite_refuses_a_reused_new_id_when_it_creates() -> None:
    known = [project("new", reg("a", "id-y"))]
    assert_refused("new_id", lambda: overwrite(known, reg("a", "id-x"), NEW))
    assert_refused("new_id", lambda: overwrite(known, reg("b", "id-x"), NEW))


def test_a_repeated_overwrite_is_unchanged() -> None:
    known = [project("1", reg("a", "id-y"))]
    first = overwrite(known, reg("a", "id-x"), NEW)
    again = overwrite([first.project], reg("a", "id-x"), ProjectId("other"))
    assert (again.project, again.outcome) == (
        first.project,
        RegisterOutcome.UNCHANGED,
    )
    assert (again.earlier, again.deleted) == (None, None)


def assert_invariants(known: list[Project]) -> None:
    """What the rules require of known projects, and preserve."""
    ids = [item.id for item in known]
    assert len(ids) == len(set(ids))
    owners: dict[str, ProjectId] = {}
    active_folders: list[PurePath] = []
    for item in known:
        folders = [PurePath(held.path) for held in item.registrations]
        assert len(folders) == len(set(folders)), item
        repo_ids = {held.repo_id for held in item.registrations}
        assert len(repo_ids) == 1, item
        if None in repo_ids:
            assert len(item.registrations) == 1, item
        for repo_id in repo_ids - {None}:
            assert repo_id is not None
            assert owners.setdefault(repo_id, item.id) == item.id, known
        if item.active:
            active_folders += folders
        else:
            assert len(item.registrations) == 1, item
    assert len(active_folders) == len(set(active_folders)), known


def saved(
    known: list[Project], changed: list[Project], deleted: ProjectId | None = None
) -> list[Project]:
    """The known projects after a caller saves an answer."""
    by_id = {item.id: item for item in known} | {item.id: item for item in changed}
    if deleted is not None:
        del by_id[deleted]
    return list(by_id.values())


def test_the_invariants_hold_through_mixed_sequences() -> None:
    # Seeded, so a failure repeats.
    choose = random.Random(3)
    seen: set[tuple[str, str]] = set()
    for _ in range(400):
        known: list[Project] = []
        for step in range(25):
            operation = choose.choice(["register", "overwrite", "remove"])
            registration = reg(
                choose.choice("abc"), choose.choice([None, "id-x", "id-y"])
            )
            new_id = ProjectId(f"p-{step}")
            before = list(known)
            try:
                if operation == "register":
                    added = register(known, registration, new_id)
                    after = saved(known, [added.project])
                    outcome = str(added.outcome)
                elif operation == "overwrite":
                    moved = overwrite(known, registration, new_id)
                    changed = [moved.project]
                    if moved.earlier is not None:
                        changed.append(moved.earlier)
                    after = saved(known, changed, moved.deleted)
                    outcome = str(moved.outcome)
                else:
                    gone = remove(known, registration)
                    after = saved(known, [gone.project] if gone.project else [])
                    outcome = str(gone.outcome)
            except Failure as failure:
                assert failure.kind is FailureKind.INVALID_INPUT
                after, outcome = known, "refused"
            assert known == before
            assert_invariants(after)
            if outcome == "unchanged":
                assert after == known
            seen.add((operation, outcome))
            known = after
    # The sequences reach every operation's every outcome.
    every = {"created", "reactivated", "updated", "unchanged", "refused"}
    assert seen == {(name, o) for name in ("register", "overwrite") for o in every} | {
        ("remove", o) for o in ("removed", "unchanged", "refused")
    }


def assert_located(
    known: list[Project], location: str, number: str, relative_path: str
) -> None:
    before = list(known)
    found = locate(known, location)
    assert (found.project, found.relative_path) == (ProjectId(number), relative_path)
    assert known == before


def assert_unknown(known: list[Project], location: str) -> None:
    with pytest.raises(Failure) as raised:
        locate(known, location)
    assert raised.value.kind is FailureKind.UNKNOWN_PROJECT
    assert folder("") not in raised.value.message


NESTED = [
    project("outer", reg("app")),
    project("inner", reg("app/lib", "id-x")),
]


@pytest.mark.parametrize(
    ("name", "number", "relative_path"),
    [
        ("app", "outer", ""),
        ("app/src/main.py", "outer", "src/main.py"),
        # A sibling whose name starts like the inner folder's.
        ("app/lib-old/x", "outer", "lib-old/x"),
        ("app/lib", "inner", ""),
        ("app/lib/a/b", "inner", "a/b"),
    ],
)
def test_the_longest_containing_folder_decides(
    name: str, number: str, relative_path: str
) -> None:
    for known in (NESTED, NESTED[::-1]):
        assert_located(known, folder(name), number, relative_path)


def test_a_trailing_separator_does_not_change_the_answer() -> None:
    assert_located(NESTED, folder("app/lib") + "/", "inner", "")


@pytest.mark.parametrize("name", ["app-old", "ap", "other/app", ""])
def test_a_location_in_no_registered_folder_is_unknown(name: str) -> None:
    assert_unknown(NESTED, folder(name))
    assert_unknown([], folder(name))


def test_an_inactive_longest_folder_is_unknown_and_the_outer_one_resolves() -> None:
    known = [
        project("outer", reg("app")),
        project("gone", reg("app/lib"), active=False),
    ]
    for order in (known, known[::-1]):
        assert_unknown(order, folder("app/lib"))
        assert_unknown(order, folder("app/lib/a"))
        assert_located(order, folder("app/src"), "outer", "src")


def test_an_active_inner_folder_resolves_inside_an_inactive_outer_one() -> None:
    known = [project("gone", reg("app"), active=False), project("in", reg("app/lib"))]
    assert_located(known, folder("app/lib/a"), "in", "a")
    assert_unknown(known, folder("app/src"))


def test_the_active_holder_of_a_folder_is_found_among_inactive_ones() -> None:
    known = [
        project("old", reg("app", "id-y"), active=False),
        project("now", reg("app", "id-x")),
    ]
    for order in (known, known[::-1]):
        assert_located(order, folder("app/a"), "now", "a")


def test_a_removed_inner_folder_is_unknown_and_does_not_fall_to_the_outer() -> None:
    gone = remove(NESTED, reg("app/lib")).project
    assert gone is not None
    known = [NESTED[0], gone]
    assert_unknown(known, folder("app/lib/a"))
    assert_located(known, folder("app/src"), "outer", "src")


def test_a_folder_a_project_forgot_falls_to_the_outer_project() -> None:
    known = [
        project("outer", reg("app")),
        project("two", reg("app/lib", "id-x"), reg("copy", "id-x")),
    ]
    changed = remove(known, reg("app/lib")).project
    assert changed is not None
    after = [known[0], changed]
    assert_located(after, folder("app/lib/a"), "outer", "lib/a")
    assert_located(after, folder("copy/a"), "two", "a")


def test_two_locations_in_one_registered_folder_locate_the_same_project() -> None:
    known = [register([], reg("a"), NEW).project]
    first = locate(known, folder("a/src/x.py"))
    second = locate(known, folder("a/docs"))
    assert first.project == second.project == NEW


def test_two_unrelated_repositories_are_and_locate_as_different_projects() -> None:
    first = register([], reg("a"), ProjectId("one")).project
    second = register([first], reg("b"), ProjectId("two"))
    assert second.outcome is RegisterOutcome.CREATED
    known = [first, second.project]
    assert_located(known, folder("a/x"), "one", "x")
    assert_located(known, folder("b/x"), "two", "x")


@pytest.mark.parametrize(
    "location",
    ["", " ", "app/src", ".", folder("app/../app"), folder("app/.."), folder("a\0")],
)
def test_a_bad_location_is_refused(location: str) -> None:
    assert_refused("location", lambda: locate(NESTED, location))
