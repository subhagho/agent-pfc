"""What the project identity rules answer.

Here so that a caller can read an answer without importing the rules.
"""

from dataclasses import dataclass
from enum import StrEnum

from agent_pfc.core.common.entries import ProjectId
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Project


class RegisterOutcome(StrEnum):
    """What registering or overwriting did to the receiving project."""

    CREATED = "created"
    REACTIVATED = "reactivated"
    # An active project gained a folder or a repo ID.
    UPDATED = "updated"
    UNCHANGED = "unchanged"


class RemoveOutcome(StrEnum):
    REMOVED = "removed"
    UNCHANGED = "unchanged"


@dataclass(frozen=True, kw_only=True)
class Registered:
    """The project a registration belongs to. Nothing to save if unchanged."""

    project: Project
    outcome: RegisterOutcome

    def __post_init__(self) -> None:
        _require("project", self.project, Project)
        _require("outcome", self.outcome, RegisterOutcome)


@dataclass(frozen=True, kw_only=True)
class Overwritten:
    """The project that received the folder, and what became of its loser."""

    project: Project
    outcome: RegisterOutcome
    # The losing project, if it keeps other folders.
    earlier: Project | None
    # A losing project left with no folder: it and its entries are to be deleted.
    deleted: ProjectId | None

    def __post_init__(self) -> None:
        _require("project", self.project, Project)
        _require("outcome", self.outcome, RegisterOutcome)
        if self.earlier is not None:
            _require("earlier", self.earlier, Project)
        if self.deleted is not None:
            _require("deleted", self.deleted, ProjectId)
            if self.deleted == self.project.id:
                raise _invalid("deleted must not name the receiving project")
            if self.earlier is not None:
                raise _invalid("deleted must be absent when earlier keeps folders")


@dataclass(frozen=True, kw_only=True)
class Removed:
    """The project a folder was removed from, or none if nothing held it."""

    project: Project | None
    outcome: RemoveOutcome

    def __post_init__(self) -> None:
        if self.project is not None:
            _require("project", self.project, Project)
        _require("outcome", self.outcome, RemoveOutcome)
        if (self.project is None) is (self.outcome is RemoveOutcome.REMOVED):
            raise _invalid("project must be present exactly when a folder is removed")


@dataclass(frozen=True, kw_only=True)
class Located:
    """The project holding a location, and the location's path inside it."""

    project: ProjectId
    # Parts joined by '/'; empty for the registered folder itself.
    relative_path: str

    def __post_init__(self) -> None:
        _require("project", self.project, ProjectId)
        _require("relative_path", self.relative_path, str)
        # A name on disk may hold a backslash or look like a drive, which a
        # module path may not, so only leaving the folder is refused.
        if self.relative_path.startswith("/") or ".." in self.relative_path.split("/"):
            raise _invalid("relative_path must stay inside the project folder")


def _require(field: str, value: object, kind: type) -> None:
    if not isinstance(value, kind):
        raise _invalid(f"{field} must be of type {kind.__name__}")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
