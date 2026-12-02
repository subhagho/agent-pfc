"""What a call to the memory server is made through, without saying how.

A Transport sends the encoded body of one request to a path and gives back the
status and body of the answer. How it reaches the server is its own affair.
"""

from dataclasses import dataclass
from typing import Protocol

from agent_pfc.core.common.failures import Failure, FailureKind

_LOWEST_STATUS = 100
_HIGHEST_STATUS = 599


class Unreachable(Exception):
    """The connection was refused or the server could not be found."""


class TimedOut(Exception):
    """A time limit passed before the answer was complete."""


@dataclass(frozen=True, kw_only=True)
class TransportAnswer:
    """What came back, before it is understood."""

    status: int
    body: bytes

    def __post_init__(self) -> None:
        # bool is a subclass of int.
        if (
            not isinstance(self.status, int)
            or isinstance(self.status, bool)
            or not _LOWEST_STATUS <= self.status <= _HIGHEST_STATUS
        ):
            raise _invalid("status must be a whole number from 100 to 599")
        if not isinstance(self.body, bytes):
            raise _invalid("body must be bytes")


class Transport(Protocol):
    """Sends one request and returns the answer.

    It raises Unreachable when the connection was refused or the server could not
    be found, TimedOut when a time limit passed, and a request_failed Failure when
    the answer is too long or the connection broke after it was made. It keeps
    nothing from one call for the next, and never returns a part of a body.
    """

    def send(self, path: str, body: bytes) -> TransportAnswer: ...


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
