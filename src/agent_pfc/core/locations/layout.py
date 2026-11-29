"""The one layout of agent-pfc's files, the same on every platform."""

import os
import sys
from pathlib import Path, PurePath

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.locations import Locations

FOLDER = ".agent-pfc"
TEMPORARY_VARIABLES = ("TMPDIR", "TEMP", "TMP")


def locate(home: PurePath, temp: PurePath) -> Locations:
    """The locations under a home and a temporary folder, in their path type."""
    root = home / FOLDER
    return Locations(
        config_file=root / "config.toml",
        data_dir=root / "data",
        model_dir=root / "models",
        log_dir=temp / FOLDER / "logs",
    )


def current_locations() -> Locations:
    """The locations for the running user on this platform."""
    try:
        home = Path.home()
    except (OSError, RuntimeError) as error:
        raise _unusable("the home folder cannot be determined") from error
    try:
        return locate(home, _temporary_folder(home))
    except Failure as error:
        raise _unusable(
            "the home and temporary folders must be absolute paths"
        ) from error


def _temporary_folder(home: Path) -> Path:
    # Not tempfile.gettempdir(): it writes a probe file to test each candidate.
    for name in TEMPORARY_VARIABLES:
        value = os.environ.get(name)
        if value:
            return Path(value)
    if sys.platform == "win32":
        return home / "AppData" / "Local" / "Temp"
    return Path("/tmp")


def _unusable(message: str) -> Failure:
    return Failure(FailureKind.INVALID_CONFIGURATION, message)
