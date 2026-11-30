"""Projects and registrations for the identity tests."""

from pathlib import Path

from agent_pfc.core.common.entries import ProjectId
from agent_pfc.core.common.projects import Project, Registration

# Absolute on whichever platform runs the tests; nothing is read from it.
ROOT = Path.cwd() / "repos"


def folder(name: str) -> str:
    return str(ROOT / name)


def reg(name: str, repo_id: str | None = None) -> Registration:
    return Registration(path=folder(name), repo_id=repo_id)


def project(number: str, *registrations: Registration, active: bool = True) -> Project:
    return Project(id=ProjectId(number), registrations=registrations, active=active)
