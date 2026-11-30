"""How registering and removing folders change projects.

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
    Registered,
    RegisterOutcome,
    Removed,
    RemoveOutcome,
)
from agent_pfc.core.common.projects import Project, Registration

# A project and its registration of the folder in question.
Holder = tuple[Project, Registration]


def register(
    known: Sequence[Project], registration: Registration, new_id: ProjectId
) -> Registered:
    """The project the registration belongs to; `new_id` is for a new one."""
    holders = _holders(known, registration.path)
    owner = _using(known, registration.repo_id)
    for project, held in holders:
        if project.active:
            return _register_held(project, held, registration, owner)

    if owner is not None:
        if owner.active:
            joined = (*owner.registrations, registration)
            return _registered(owner, joined, RegisterOutcome.UPDATED)
        return _registered(owner, (registration,), RegisterOutcome.REACTIVATED)

    # No holder is active from here on.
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

    if any(project.id == new_id for project in known):
        raise _invalid("new_id already belongs to a known project")
    created = Project(id=new_id, registrations=(registration,), active=True)
    return Registered(project=created, outcome=RegisterOutcome.CREATED)


def remove(known: Sequence[Project], registration: Registration) -> Removed:
    """Take the folder from the active project holding it; nothing is deleted."""
    for project, held in _holders(known, registration.path):
        if not project.active:
            continue
        if registration.repo_id not in (None, held.repo_id):
            raise _invalid(
                "repo_id differs from the one the folder is registered with: "
                "remove it with that ID or with none"
            )
        others = tuple(other for other in project.registrations if other != held)
        # A project losing its last folder keeps it, to be recognised again.
        changed = (
            replace(project, registrations=others)
            if others
            else replace(project, active=False)
        )
        return Removed(project=changed, outcome=RemoveOutcome.REMOVED)
    return Removed(project=None, outcome=RemoveOutcome.UNCHANGED)


def _register_held(
    project: Project,
    held: Registration,
    registration: Registration,
    owner: Project | None,
) -> Registered:
    """Register a folder that the active `project` already holds."""
    if registration.repo_id in (None, held.repo_id):
        return Registered(project=project, outcome=RegisterOutcome.UNCHANGED)
    if held.repo_id is None and owner is None:
        # Held by path alone, so this is the project's only registration.
        return _registered(project, (registration,), RegisterOutcome.UPDATED)
    raise _invalid(
        "repo_id conflicts with how the folder is registered: use overwrite, "
        "or remove the folder and register it again"
    )


def _registered(
    project: Project,
    registrations: tuple[Registration, ...],
    outcome: RegisterOutcome,
) -> Registered:
    """`project`, active with `registrations`."""
    changed = replace(project, registrations=registrations, active=True)
    return Registered(project=changed, outcome=outcome)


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
