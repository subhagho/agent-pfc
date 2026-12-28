"""Where the memory store runs, and how long a write waits for its turn.

The definitions name no product and do no input or output. A store takes them
when it is opened.
"""

from dataclasses import dataclass
from enum import StrEnum

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_count


class StoreMode(StrEnum):
    """How a store is used: on this machine, on a server, or both."""

    LOCAL = "local"
    SERVER = "server"
    SERVER_PLUS_LOCAL = "server_plus_local"


@dataclass(frozen=True, kw_only=True)
class StoreSettings:
    """The mode of a store and the longest a write waits for the write lock.

    For `server_plus_local` the mode is that of the machine-side store.
    """

    mode: StoreMode
    # A write that waits longer than this fails, and its caller repeats it.
    write_wait_seconds: int = 60

    def __post_init__(self) -> None:
        if not isinstance(self.mode, StoreMode):
            raise Failure(FailureKind.INVALID_INPUT, "mode must be a StoreMode")
        require_count("write_wait_seconds", self.write_wait_seconds)

    @property
    def accepts_personal(self) -> bool:
        """Whether the store keeps personal entries: not one on a server."""
        return self.mode is not StoreMode.SERVER
