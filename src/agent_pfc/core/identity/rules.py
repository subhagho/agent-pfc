"""The project identity rules: how folders join projects, and which holds a path.

The rules read and write nothing: each takes the known projects and returns new
values for a caller to save. Paths are already canonical, and are compared as
the running platform compares them.

Known projects keep these rules, and every answer preserves them: a repo ID
belongs to at most one project; a folder is held by at most one active project;
a project's registrations all carry the same ID, or are a single one without an
ID; and an inactive project holds one registration.
"""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import PurePath

from agent_pfc.core.common.entries import ProjectId
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.identity import (
    Located,
    Overwritten,
    Registered,
    RegisterOutcome,
    Removed,
    RemoveOutcome,
)
from agent_pfc.core.common.projects import Project, Registration
from agent_pfc.core.utils.validation import require_text

# A project and its registration of the folder in question.
Holder = tuple[Project, Registration]


def register(
    known: Sequence[Project], registration: Registration, new_id: ProjectId
) -> Registered:
    """The project the registration belongs to; `new_id` is for a new one."""
    owner = _using(known, registration.repo_id)
    active = _active_holder(known, registration.path)
    if active is not None:
        return _register_held(*active, registration, owner)
    if owner is not None:
        return _join(owner, registration)

    # No holder of the folder is active from here on.
    holders = _holders(known, registration.path)
    path_only = [holder for holder in holders if holder[1].repo_id is None]
    if registration.repo_id is not None:
        if path_only:
            project = path_only[0][0]
            return _registered(project, (registration,), RegisterOutcome.REACTIVATED)
    elif holders:
        chosen = path_only if len(path_only) == 1 else holders
        if len(chosen) > 1:
            raise _invalid(
                "repo_id is needed: several inactive projects held this folder"
            )
        project, held = chosen[0]
        return _registered(project, (held,), RegisterOutcome.REACTIVATED)

    return _create(known, registration, new_id)


def overwrite(
    known: Sequence[Project], registration: Registration, new_id: ProjectId
) -> Overwritten:
    """Register, moving the folder to its repo ID where `register` would refuse.

    A losing project left without a folder is named for the caller to delete.
    """
    if registration.repo_id is None:
        raise _invalid("repo_id is needed to overwrite a registration")
    owner = _using(known, registration.repo_id)
    active = _active_holder(known, registration.path)
    if active is None or not _conflicts(active[1], registration, owner):
        result = register(known, registration, new_id)
        return Overwritten(
            project=result.project,
            outcome=result.outcome,
            earlier=None,
            deleted=None,
        )

    # The loser's ID differs from the stated one, so it is not the owner.
    loser, held = active
    received = (
        _create(known, registration, new_id)
        if owner is None
        else _join(owner, registration)
    )
    earlier = _without(loser, held)
    return Overwritten(
        project=received.project,
        outcome=received.outcome,
        earlier=earlier,
        deleted=loser.id if earlier is None else None,
    )


def remove(known: Sequence[Project], registration: Registration) -> Removed:
    """Take the folder from the active project holding it; nothing is deleted."""
    active = _active_holder(known, registration.path)
    if active is None:
        return Removed(project=None, outcome=RemoveOutcome.UNCHANGED)
    project, held = active
    if registration.repo_id not in (None, held.repo_id):
        raise _invalid(
            "repo_id differs from the one the folder is registered with: "
            "remove it with that ID or with none"
        )
    # A project losing its last folder keeps it, to be recognised again.
    changed = _without(project, held) or replace(project, active=False)
    return Removed(project=changed, outcome=RemoveOutcome.REMOVED)


def locate(known: Sequence[Project], location: str) -> Located:
    """The project holding a location, decided by its longest registered folder.

    A longest folder held only by inactive projects is unknown: an outer
    project's folder does not stand in for it.
    """
    path = PurePath(require_text("location", location))
    if not path.is_absolute():
        raise _invalid("location must be absolute")
    if ".." in path.parts:
        raise _invalid("location must not contain '..'")
    containing = [
        (project, PurePath(held.path))
        for project in known
        for held in project.registrations
        if path.is_relative_to(held.path)
    ]
    # Folders containing one path and having as many parts are the same folder.
    longest = max((len(folder.parts) for _, folder in containing), default=0)
    for project, folder in containing:
        if project.active and len(folder.parts) == longest:
            return Located(
                project=project.id,
                relative_path="/".join(path.parts[longest:]),
            )
    raise Failure(
        FailureKind.UNKNOWN_PROJECT, "location is not in a registered repository"
    )


def _register_held(
    project: Project,
    held: Registration,
    registration: Registration,
    owner: Project | None,
) -> Registered:
    """Register a folder that the active `project` already holds."""
    if _conflicts(held, registration, owner):
        raise _invalid(
            "repo_id conflicts with how the folder is registered: use overwrite, "
            "or remove the folder and register it again"
        )
    if registration.repo_id in (None, held.repo_id):
        return Registered(project=project, outcome=RegisterOutcome.UNCHANGED)
    # Held by path alone, so this is the project's only registration.
    return _registered(project, (registration,), RegisterOutcome.UPDATED)


def _conflicts(
    held: Registration, registration: Registration, owner: Project | None
) -> bool:
    """Whether the ID stated for a held folder points to another project.

    An ID nobody uses may be attached to a folder held by path alone.
    """
    if registration.repo_id in (None, held.repo_id):
        return False
    return held.repo_id is not None or owner is not None


def _join(owner: Project, registration: Registration) -> Registered:
    """Give the folder to the project using the registration's ID."""
    if owner.active:
        joined = (*owner.registrations, registration)
        return _registered(owner, joined, RegisterOutcome.UPDATED)
    return _registered(owner, (registration,), RegisterOutcome.REACTIVATED)


def _create(
    known: Sequence[Project], registration: Registration, new_id: ProjectId
) -> Registered:
    if any(project.id == new_id for project in known):
        raise _invalid("new_id already belongs to a known project")
    created = Project(id=new_id, registrations=(registration,), active=True)
    return Registered(project=created, outcome=RegisterOutcome.CREATED)


def _without(project: Project, held: Registration) -> Project | None:
    """`project` without the folder, or none if it had no other."""
    others = tuple(other for other in project.registrations if other != held)
    return replace(project, registrations=others) if others else None


def _registered(
    project: Project,
    registrations: tuple[Registration, ...],
    outcome: RegisterOutcome,
) -> Registered:
    """`project`, active with `registrations`."""
    changed = replace(project, registrations=registrations, active=True)
    return Registered(project=changed, outcome=outcome)


def _active_holder(known: Sequence[Project], path: str) -> Holder | None:
    for holder in _holders(known, path):
        if holder[0].active:
            return holder
    return None


def _holders(known: Sequence[Project], path: str) -> list[Holder]:
    folder = PurePath(path)
    return [
        (project, registration)
        for project in known
        for registration in project.registrations
        if PurePath(registration.path) == folder
    ]


def _using(known: Sequence[Project], repo_id: str | None) -> Project | None:
    """The project the repo ID belongs to, if there is one."""
    if repo_id is None:
        return None
    for project in known:
        if any(held.repo_id == repo_id for held in project.registrations):
            return project
    return None


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
