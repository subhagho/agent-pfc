"""What both backends do with a model between loading it and using it."""

import contextlib
from collections.abc import Iterator
from typing import Any

from agent_pfc.core.common.models import VerifiedModel
from agent_pfc.core.runtime.errors import backend_failed
from agent_pfc.core.utils.files import file_identity


@contextlib.contextmanager
def accepting(model_name: str, file: VerifiedModel, loaded: Any) -> Iterator[None]:
    """Check what was loaded from `file`, and close it if it is refused.

    Raises a backend_failed Failure when the file is no longer the one that was
    checked, so what was loaded may not be it. A check made in the body that
    raises closes `loaded` too.
    """
    try:
        _require_unchanged(model_name, file)
        yield
    except BaseException:
        loaded.close()
        raise


def _require_unchanged(model_name: str, file: VerifiedModel) -> None:
    changed = "has a file that changed while it was loaded"
    try:
        identity = file_identity(file.path)
    except OSError as error:
        raise backend_failed(model_name, changed, error) from None
    if identity != file.identity:
        raise backend_failed(model_name, changed)
