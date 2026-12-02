"""Mapping what a memory server answered to the failures modules raise."""

from agent_pfc.core.common.failures import Failure, FailureKind


def failure_for_status(status: object, kind_name: object, message: object) -> Failure:
    """The shared failure for a failed answer; it never raises.

    A kind the server names that is one of the shared kinds is kept. Any other
    failed answer is request_failed, carrying the status.
    """
    text = message.strip() if isinstance(message, str) else ""
    # Only a plausible HTTP status is shown: formatting an enormous integer raises.
    code = status if _is_http_status(status) else None
    if isinstance(kind_name, str) and kind_name in list(FailureKind):
        named = FailureKind(kind_name)
        return Failure(named, text or f"the server answered {named.value}")
    shown = "an unknown status" if code is None else f"status {code}"
    detail = f": {text}" if text else ""
    message_out = f"the server failed the request with {shown}{detail}"
    return Failure(FailureKind.REQUEST_FAILED, message_out)


def _is_http_status(status: object) -> bool:
    return isinstance(status, int) and not isinstance(status, bool) and (
        100 <= status <= 599
    )
