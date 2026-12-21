"""The default user provider: the operating-system user, as it is detected.

This reads the operating system, so it lives outside core.common. It makes no
link to an organisation user: only a provider that knows one can say so.
"""

from collections.abc import Callable

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.users import UserId, UserLink
from agent_pfc.core.machine_user.system import system_user


class MachineUserProvider:
    """Returns the user the operating system says is running agent-pfc.

    The name is kept exactly as the system gives it, with any domain it holds.
    It is never hashed or derived, and when the system gives no name no name is
    guessed.
    """

    def __init__(self, lookup: Callable[[], str] = system_user) -> None:
        # Replaceable, so that a test does not depend on who runs it.
        self._lookup = lookup

    def current_link(self) -> UserLink:
        """The machine user, with no external user and no provider.

        Raises an unavailable Failure, without a user name in its message, when
        the system gives no name that can be kept as a user id.
        """
        try:
            name = self._lookup()
        except (OSError, KeyError, ImportError):
            raise _unavailable() from None
        if not _can_be_sent(name):
            raise _unavailable()
        try:
            return UserLink(machine=UserId(name))
        except Failure:
            # The refusal names what is wrong with the name, never the name.
            raise _unavailable() from None


def _can_be_sent(name: object) -> bool:
    """A name is stored and sent, so it must be text that UTF-8 can encode.

    The system can hand back a name with bytes that are not text; Python keeps
    those as lone surrogates, which UTF-8 cannot encode.
    """
    if not isinstance(name, str):
        return False
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _unavailable() -> Failure:
    return Failure(
        FailureKind.UNAVAILABLE,
        "the system gave no user name that can be used as a user id",
    )
