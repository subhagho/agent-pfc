"""Which module paths apply to a set of paths in one project."""

from collections.abc import Sequence

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_relative_path


def modules_containing(relative_paths: Sequence[str]) -> tuple[str, ...]:
    """Each path's parent directories and the path itself, without repeats.

    A path is parts joined by '/', and empty means the project folder, which is
    never a module. The path itself is listed because it may be a directory.
    A name that no module path may hold is left out, with all below it.
    """
    # A single string is a sequence too, of one-letter paths.
    if isinstance(relative_paths, str):
        raise _invalid()
    # A dict keeps the order of first appearance.
    found: dict[str, None] = {}
    for path in relative_paths:
        if path == "":
            continue
        if not isinstance(path, str) or {"", ".", ".."} & set(path.split("/")):
            raise _invalid()
        parts = path.split("/")
        for end in range(1, len(parts) + 1):
            try:
                module = require_relative_path("relative_paths", "/".join(parts[:end]))
            except Failure:
                break
            found[module] = None
    return tuple(found)


def _invalid() -> Failure:
    return Failure(
        FailureKind.INVALID_INPUT,
        "relative_paths must be a list of paths joined by '/', "
        "with no empty, '.' or '..' part",
    )
