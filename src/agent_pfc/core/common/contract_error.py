"""The body of a failed answer of the memory server, and how it is read.

The server writes an ErrorAnswer when it fails a request; the client reads the
body of a failed answer with failure_from_error_body, which never raises.
"""

from dataclasses import dataclass
from json import loads

from agent_pfc.core.common.contract_checks import require_instance, require_version
from agent_pfc.core.common.contract_codec import decode_value
from agent_pfc.core.common.contract_version import CONTRACT_VERSION, ContractVersion
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_text

# A message of a failed answer comes from another process: it is cut to this.
MAX_MESSAGE_CHARS = 1000

_FALLBACK = "the server failed the request"


@dataclass(frozen=True, kw_only=True)
class ErrorAnswer:
    """What the server answers when it fails a request."""

    version: ContractVersion
    kind: FailureKind
    message: str

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("kind", self.kind, FailureKind)
        require_text("message", self.message)


def failure_from_error_body(status: object, body: object) -> Failure:
    """The shared failure that the body of a failed answer holds; never raises.

    A valid ErrorAnswer gives its kind and message. A body of a version this side
    cannot understand gives incompatible_version. Anything else gives
    request_failed with the status; a body that is not valid is not repeated.
    """
    try:
        return _failure(status, body)
    except Exception:
        return Failure(FailureKind.REQUEST_FAILED, _FALLBACK)


def _failure(status: object, body: object) -> Failure:
    data = _parse(body)
    if isinstance(data, dict) and "version" in data:
        try:
            sent = decode_value(ContractVersion, data["version"], "version")
        except Failure:
            return _unreadable(status)
        if not CONTRACT_VERSION.compatible_with(sent):
            return Failure(
                FailureKind.INCOMPATIBLE_VERSION,
                f"this side speaks contract version {CONTRACT_VERSION} "
                f"and cannot understand version {sent}",
            )
        try:
            answer = decode_value(ErrorAnswer, data, "")
        except Failure:
            return _unreadable(status)
        return Failure(answer.kind, _cut(answer.message))
    return _unreadable(status)


def _parse(body: object) -> object:
    if not isinstance(body, bytes | bytearray) or not body:
        return None
    try:
        return loads(bytes(body).decode("utf-8"))
    except (ValueError, RecursionError):
        # Not JSON, or nested so deeply that it cannot be read: not an answer.
        return None


def _cut(message: str) -> str:
    if len(message) <= MAX_MESSAGE_CHARS:
        return message
    return message[:MAX_MESSAGE_CHARS] + "..."


def _unreadable(status: object) -> Failure:
    shown = f"status {status}" if _is_http_status(status) else "an unknown status"
    return Failure(FailureKind.REQUEST_FAILED, f"{_FALLBACK} with {shown}")


def _is_http_status(status: object) -> bool:
    # Only a plausible status is shown: formatting an enormous integer raises.
    return (
        isinstance(status, int)
        and not isinstance(status, bool)
        and 100 <= status <= 599
    )
