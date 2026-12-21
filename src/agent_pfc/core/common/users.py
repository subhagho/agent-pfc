"""Who a user is, and how a provider says so.

A user id is kept exactly as it was detected, namespace and domain included, so
an entry on a server can be traced to the account that stated it. It is never
hashed, trimmed or derived. Two ids are equal when their lower-cased text is
equal, and the original text is kept.

A machine user is linked to an organisation user only by a provider that says
so. Nothing here guesses a link from names.

This module is named `users` because `identity` already means project identity.
"""

import unicodedata
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from agent_pfc.core.utils.failures import Failure, FailureKind


@dataclass(frozen=True, eq=False)
class UserId:
    """A user, exactly as detected.

    Any text that is not empty, holds no control character and can be encoded
    as UTF-8 is accepted, so a domain account such as DOMAIN\\alice or an
    address such as alice@example.org is kept as it is. The last check is there
    because an id is stored and sent: an operating system can hand back a name
    with bytes that are not text. It is not held to the portable file-name
    rule, so a store that needs a safe name encodes the id itself.
    """

    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or not self.value:
            raise _invalid("user must be text that is not empty")
        if any(unicodedata.category(character) == "Cc" for character in self.value):
            raise _invalid("user must not contain a control character")
        try:
            self.value.encode("utf-8")
        except UnicodeEncodeError:
            # The encoder's own error quotes the value, so it is not chained.
            raise _invalid("user must be text that UTF-8 can encode") from None

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UserId):
            return NotImplemented
        return self.value.lower() == other.value.lower()

    def __hash__(self) -> int:
        return hash(self.value.lower())


@dataclass(frozen=True, kw_only=True)
class UserLink:
    """A machine user and, when a provider linked them, an organisation user.

    The external user and the provider that made the link are both present or
    both absent.
    """

    machine: UserId
    external: UserId | None = None
    # What the provider calls itself. Common names no product.
    provider: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.machine, UserId):
            raise _invalid("machine must be a UserId")
        if self.external is not None and not isinstance(self.external, UserId):
            raise _invalid("external must be a UserId")
        if self.external is None and self.provider is not None:
            raise _invalid("external is required when provider is given")
        if self.external is not None and self.provider is None:
            raise _invalid("provider is required when external is given")
        if self.provider is not None:
            _require_provider(self.provider)

    @property
    def user(self) -> UserId:
        """The organisation user when linked, else the machine user."""
        return self.machine if self.external is None else self.external


@runtime_checkable
class UserProvider(Protocol):
    """Says who the current user is.

    The machine user is the default. A source of organisation users, such as a
    single sign-on login, stands in for it without any change to these types.
    Raises an unavailable Failure when it cannot say.
    """

    def current_link(self) -> UserLink: ...


def _require_provider(provider: object) -> None:
    if not isinstance(provider, str) or not provider.strip():
        raise _invalid("provider must be text that is not blank")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
