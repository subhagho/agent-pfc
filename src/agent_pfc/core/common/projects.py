"""Registered repositories, and which scopes apply to a piece of work."""

from dataclasses import dataclass
from pathlib import PurePath

from agent_pfc.core.common.entries import ProjectId, Reach, ScopeKey
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.users import UserId
from agent_pfc.core.utils.validation import (
    require_relative_path,
    require_text,
)


@dataclass(frozen=True, kw_only=True)
class Registration:
    """What a caller registers: a repository's path and, if it has one, its ID."""

    # Absolute on the running platform; kept as given.
    path: str
    # The caller's own identifier, treated as opaque text.
    repo_id: str | None = None

    def __post_init__(self) -> None:
        require_text("path", self.path)
        if not PurePath(self.path).is_absolute():
            raise _invalid("path must be absolute")
        if self.repo_id is not None:
            require_text("repo_id", self.repo_id)


@dataclass(frozen=True, kw_only=True)
class Project:
    """A registered repository. An inactive one keeps its last registrations."""

    id: ProjectId
    registrations: tuple[Registration, ...]
    active: bool

    def __post_init__(self) -> None:
        if not isinstance(self.id, ProjectId):
            raise _invalid("id must be a ProjectId")
        if not isinstance(self.registrations, tuple) or not all(
            isinstance(registration, Registration)
            for registration in self.registrations
        ):
            raise _invalid("registrations must be a tuple of Registration")
        if not self.registrations:
            raise _invalid("registrations must not be empty")
        if not isinstance(self.active, bool):
            raise _invalid("active must be true or false")


@dataclass(frozen=True, kw_only=True)
class Eligibility:
    """The scopes that apply to a piece of work in one project."""

    project: ProjectId
    # The module paths that apply, parents included by whoever lists them.
    modules: tuple[str, ...]
    user: UserId | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.project, ProjectId):
            raise _invalid("project must be a ProjectId")
        if not isinstance(self.modules, tuple):
            raise _invalid("modules must be a tuple of paths")
        for module in self.modules:
            require_relative_path("modules", module)
        if self.user is not None and not isinstance(self.user, UserId):
            raise _invalid("user must be a UserId")

    def includes(self, key: ScopeKey) -> bool:
        """Whether entries with this key apply."""
        # UserId compares in lower case, so a user is the same user in any case.
        if key.is_personal and key.user != self.user:
            return False
        if key.reach is Reach.GLOBAL:
            return True
        if key.project != self.project:
            return False
        return key.reach is Reach.PROJECT or key.module_path in self.modules


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
