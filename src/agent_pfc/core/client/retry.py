"""When a failed connection is tried again."""

import math
from dataclasses import dataclass

from agent_pfc.core.common.failures import Failure, FailureKind

_MOST_ATTEMPTS = 10
_LONGEST_WAIT_SECONDS = 10


@dataclass(frozen=True, kw_only=True)
class RetryPolicy:
    """How many tries a call gets in all, and the pause between them.

    Only a connection that could not be made is tried again, by the client: a
    time-out or an answer is never retried, as the server may have acted on it.
    """

    attempts: int = 3
    wait_seconds: float = 0.2

    def __post_init__(self) -> None:
        # bool is a subclass of int.
        if (
            not isinstance(self.attempts, int)
            or isinstance(self.attempts, bool)
            or not 1 <= self.attempts <= _MOST_ATTEMPTS
        ):
            raise _invalid(
                f"attempts must be a whole number from 1 to {_MOST_ATTEMPTS}"
            )
        wait: object = self.wait_seconds
        if (
            not isinstance(wait, int | float)
            or isinstance(wait, bool)
            # A whole number is finite, and a huge one overflows isfinite.
            or (isinstance(wait, float) and not math.isfinite(wait))
            or not 0 <= wait <= _LONGEST_WAIT_SECONDS
        ):
            raise _invalid(
                f"wait_seconds must be a number from 0 to {_LONGEST_WAIT_SECONDS}"
            )


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
