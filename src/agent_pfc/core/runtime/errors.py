"""The Failures the model backends raise, so that both raise them alike."""

import logging

from agent_pfc.core.common.failures import Failure, FailureKind

_log = logging.getLogger(__name__)


def backend_failed(
    model_name: str, what: str, error: BaseException | None = None
) -> Failure:
    """A backend_failed Failure naming the model and saying nothing of the cause.

    The cause is not chained and its text is never used, as it can hold a path
    or a part of a text. Its class alone is logged, for whoever must find it.
    """
    if error is not None:
        _log.debug("%s %s: %s", model_name, what, type(error).__name__)
    return Failure(FailureKind.BACKEND_FAILED, f"{model_name} {what}")

