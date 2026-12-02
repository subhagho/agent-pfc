"""Mapping what a memory server answered to the failures modules raise."""

from agent_pfc.core.common.failures import Failure, FailureKind

_FALLBACK = "the server failed the request"


def failure_for_status(status: object, kind_name: object, message: object) -> Failure:
    """The shared failure for a failed answer; it never raises.

    A kind the server names that is one of the shared kinds is kept. Any other
    failed answer is request_failed, carrying the status. The arguments come from
    another process, so nothing about them is trusted, not even their methods.
    """
    try:
        return _failure(status, kind_name, message)
    except Exception:
        # A value whose own methods raise must still give the caller a failure.
        return Failure(FailureKind.REQUEST_FAILED, _FALLBACK)


def _failure(status: object, kind_name: object, message: object) -> Failure:
    text = message.strip() if isinstance(message, str) else ""
    if isinstance(kind_name, str) and kind_name in list(FailureKind):
        named = FailureKind(kind_name)
        return Failure(named, text or f"the server answered {named.value}")
    shown = f"status {status}" if _is_http_status(status) else "an unknown status"
    detail = f": {text}" if text else ""
    return Failure(FailureKind.REQUEST_FAILED, f"{_FALLBACK} with {shown}{detail}")


def _is_http_status(status: object) -> bool:
    # Only a plausible status is shown: formatting an enormous integer raises.
    return (
        isinstance(status, int)
        and not isinstance(status, bool)
        and 100 <= status <= 599
    )
