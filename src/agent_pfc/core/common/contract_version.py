"""The version of the memory server contract and when two sides can talk."""

from dataclasses import dataclass

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_position

# A version number is a small whole number. The bound keeps a hostile value from
# making a message, or the text of one, enormous: printing a number of thousands
# of digits raises.
MAX_VERSION_NUMBER = 2**31 - 1


@dataclass(frozen=True, kw_only=True, order=True)
class ContractVersion:
    """Which form of the contract a side speaks.

    The major number changes when a request or answer stops being understood by
    the other side. The minor number changes when something is added that only an
    upgraded receiver understands, so receivers are upgraded before senders.
    """

    major: int
    minor: int

    def __post_init__(self) -> None:
        for field in ("major", "minor"):
            number = require_position(field, getattr(self, field))
            if number > MAX_VERSION_NUMBER:
                raise Failure(
                    FailureKind.INVALID_INPUT,
                    f"{field} must be at most {MAX_VERSION_NUMBER}",
                )

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}"

    def compatible_with(self, sender: "ContractVersion") -> bool:
        """Whether this side, as receiver, understands what `sender` speaks.

        The majors must be equal, and this side's minor must not be below the
        sender's: a newer sender may use what this side does not know.
        """
        return self.major == sender.major and self.minor >= sender.minor

    def require_compatible(self, sender: "ContractVersion") -> None:
        """Raise an incompatible_version Failure naming both versions if not."""
        if not self.compatible_with(sender):
            raise Failure(
                FailureKind.INCOMPATIBLE_VERSION,
                f"this side speaks contract version {self} "
                f"and cannot understand version {sender}",
            )


# The version this code speaks. Both sides of a call take it from here.
CONTRACT_VERSION = ContractVersion(major=1, minor=0)
