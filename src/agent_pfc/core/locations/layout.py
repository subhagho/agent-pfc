"""The one layout of agent-pfc's files, the same on every platform."""

import os
import sys
from collections.abc import Iterator
from pathlib import Path, PurePath

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.locations import Locations

FOLDER = ".agent-pfc"
TEMPORARY_VARIABLES = ("TMPDIR", "TEMP", "TMP")


def locate(home: PurePath, temp: PurePath, user_id: int | None = None) -> Locations:
    """The locations under a home and a temporary folder, in their path type.

    A user ID names agent-pfc's temporary folder, so that users who share a
    temporary folder each have their own.
    """
    root = home / FOLDER
    own = FOLDER if user_id is None else f"{FOLDER}-{user_id}"
    return Locations(
        config_file=root / "config.toml",
        data_dir=root / "data",
        model_dir=root / "models",
        log_dir=temp / own / "logs",
    )


def current_locations() -> Locations:
    """The locations for the running user on this platform.

    Raises an invalid_configuration Failure when the home folder cannot be
    reliably determined or no temporary folder can be written in. Nothing is
    created or written.
    """
    home = _home_folder()
    # Windows has no such ID.
    user = getattr(os, "geteuid", None)
    return locate(home, _temporary_folder(home), None if user is None else user())


def _home_folder() -> Path:
    unreliable = "the home folder cannot be reliably determined"
    try:
        home = Path.home()
    except (OSError, RuntimeError) as error:
        raise _unusable(unreliable) from error
    # An empty HOME is read as the root, which is its own parent.
    plain = Path(os.path.normpath(home))
    if not home.is_absolute() or plain == plain.parent:
        raise _unusable(unreliable)
    return home


def _temporary_folder(home: Path) -> Path:
    # Not tempfile.gettempdir(): it writes a probe file to test each candidate.
    for folder in _temporary_candidates(home):
        if _is_usable(folder):
            return folder
    names = ", ".join(TEMPORARY_VARIABLES)
    raise _unusable(
        f"no writable temporary folder was found; one of {names} can name it"
    )


def _temporary_candidates(home: Path) -> Iterator[Path]:
    """The platform's usual folders and those the variables name, in order.

    On Windows the variables come first. Elsewhere they come last, so that
    processes agree whatever their environment.
    """
    values = (os.environ.get(name) for name in TEMPORARY_VARIABLES)
    named = [Path(value) for value in values if value]
    if sys.platform == "win32":
        yield from named
        yield home / "AppData" / "Local" / "Temp"
        system = os.environ.get("SystemRoot")
        if system:
            yield Path(system) / "Temp"
        yield from (Path("C:/Temp"), Path("C:/Tmp"))
    else:
        yield from (Path("/tmp"), Path("/var/tmp"), Path("/usr/tmp"))
        yield from named


def _is_usable(folder: Path) -> bool:
    """Whether it is a folder the system says this user can write in."""
    if not folder.is_absolute():
        return False
    effective = os.access in os.supports_effective_ids
    try:
        return folder.is_dir() and os.access(
            folder, os.W_OK | os.X_OK, effective_ids=effective
        )
    except OSError:
        return False


def _unusable(message: str) -> Failure:
    return Failure(FailureKind.INVALID_CONFIGURATION, message)
