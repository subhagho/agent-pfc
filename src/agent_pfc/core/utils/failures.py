"""The failures modules raise across their boundaries."""

from enum import StrEnum


class FailureKind(StrEnum):
    """What went wrong, so that a caller can tell failures apart."""

    INVALID_INPUT = "invalid_input"
    INVALID_CONFIGURATION = "invalid_configuration"
    UNKNOWN_PROJECT = "unknown_project"
    SERVER_UNREACHABLE = "server_unreachable"
    INCOMPATIBLE_VERSION = "incompatible_version"
    REQUEST_FAILED = "request_failed"
    BACKEND_FAILED = "backend_failed"
    # Something the machine should be able to say, and cannot: who the user is.
    UNAVAILABLE = "unavailable"


class Failure(Exception):
    """A failure of a known kind, with a message a user can act on."""

    def __init__(self, kind: FailureKind, message: str) -> None:
        # A bad argument is a mistake in the code raising the failure.
        if not isinstance(kind, FailureKind):
            raise TypeError("kind must be a FailureKind")
        if not message.strip():
            raise ValueError("message must not be blank")
        super().__init__(message)
        self.kind = kind
        self.message = message

    def __reduce__(self) -> tuple[type, tuple[FailureKind, str], dict[str, object]]:
        # The default rebuilds from `args`, which lacks the kind. Copying and
        # pickling both come through here; the state carries added attributes.
        return type(self), (self.kind, self.message), self.__dict__.copy()
