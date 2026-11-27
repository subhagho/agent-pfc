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
