"""Requests and answers for registering, removing and finding repositories.

They carry what the caller gave, unchanged: the server converts paths, as it
alone can read the file system.
"""

from dataclasses import dataclass
from pathlib import PurePath

from agent_pfc.core.common.contract_checks import require_instance, require_version
from agent_pfc.core.common.contract_version import ContractVersion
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


@dataclass(frozen=True, kw_only=True)
class RegisterRequest:
    version: ContractVersion
    registration: Registration

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("registration", self.registration, Registration)


@dataclass(frozen=True, kw_only=True)
class RegisterResponse:
    version: ContractVersion
    project: Project
    outcome: RegisterOutcome

    def __post_init__(self) -> None:
        require_version(self.version)
        # The identity definition refuses what it refuses.
        Registered(project=self.project, outcome=self.outcome)


@dataclass(frozen=True, kw_only=True)
class RemoveRequest:
    version: ContractVersion
    registration: Registration

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("registration", self.registration, Registration)


@dataclass(frozen=True, kw_only=True)
class RemoveResponse:
    version: ContractVersion
    # None when nothing held the folder.
    project: Project | None
    outcome: RemoveOutcome

    def __post_init__(self) -> None:
        require_version(self.version)
        Removed(project=self.project, outcome=self.outcome)


@dataclass(frozen=True, kw_only=True)
class OverwriteRequest:
    """Moves a folder another project holds to the project of the repository ID.

    Separate from registering, so that a move is never done by accident.
    """

    version: ContractVersion
    registration: Registration

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("registration", self.registration, Registration)
        if self.registration.repo_id is None:
            raise Failure(
                FailureKind.INVALID_INPUT,
                "registration.repo_id is required: a folder moves only to a "
                "named project",
            )


@dataclass(frozen=True, kw_only=True)
class OverwriteResponse:
    version: ContractVersion
    project: Project
    outcome: RegisterOutcome
    # The losing project, if it keeps other folders.
    earlier: Project | None
    # The losing project, if this took its last folder and it was deleted.
    deleted: ProjectId | None

    def __post_init__(self) -> None:
        require_version(self.version)
        Overwritten(
            project=self.project,
            outcome=self.outcome,
            earlier=self.earlier,
            deleted=self.deleted,
        )


@dataclass(frozen=True, kw_only=True)
class ResolveRequest:
    version: ContractVersion
    # Absolute and not yet converted: the server makes it canonical.
    location: str

    def __post_init__(self) -> None:
        require_version(self.version)
        require_text("location", self.location)
        if not PurePath(self.location).is_absolute():
            raise Failure(FailureKind.INVALID_INPUT, "location must be absolute")


@dataclass(frozen=True, kw_only=True)
class ResolveResponse:
    version: ContractVersion
    located: Located

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("located", self.located, Located)
