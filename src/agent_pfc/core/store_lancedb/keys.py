"""The keys the store keeps as column values, and the filters that select rows.

A key is the hex of a text, so no user id or module path is ever part of a
filter, a table name or a file name. The filters are the backend's own filter
language, which is why they live here and not in core/common.
"""

from collections.abc import Sequence

from agent_pfc.core.common.entries import Reach
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility
from agent_pfc.core.utils.validation import require_identifier

_HEX_DIGITS = frozenset("0123456789abcdef")
# surrogatepass keeps a lone surrogate, so a user id is never refused or changed.
_ENCODING = "utf-8"
_ERRORS = "surrogatepass"
NOTHING = "1 = 0"


def exact_key(text: str) -> str:
    """The hex of the text exactly as given, with no case folding."""
    return text.encode(_ENCODING, _ERRORS).hex()


def safe_key(text: str) -> str:
    """The hex of the lower-cased text: the same user in any case is one key."""
    return exact_key(text.lower())


def key_text(key: str) -> str:
    """The text a key was made from, in the case the key holds."""
    if len(key) % 2 or not set(key) <= _HEX_DIGITS:
        raise Failure(
            FailureKind.INVALID_INPUT,
            "key must be an even number of digits from 0-9 and a-f",
        )
    return bytes.fromhex(key).decode(_ENCODING, _ERRORS)


def visibility_filter(eligibility: Eligibility) -> str:
    """The rows whose scope key `Eligibility.includes` accepts.

    Every literal is a project id with single quotes doubled or a hex key.
    """
    if eligibility.user is None:
        personal = "user_key IS NULL"
    else:
        user = _quote(safe_key(eligibility.user.value))
        personal = f"(user_key IS NULL OR user_key = {user})"
    project = _quote(eligibility.project.value)
    inside = f"reach = {_quote(Reach.PROJECT)}"
    if eligibility.modules:
        keys = ", ".join(_quote(exact_key(module)) for module in eligibility.modules)
        inside = (
            f"({inside} OR (reach = {_quote(Reach.MODULE)} "
            f"AND module_key IN ({keys})))"
        )
    reach = f"(reach = {_quote(Reach.GLOBAL)} OR (project = {project} AND {inside}))"
    return f"{personal} AND {reach}"


def id_filter(ids: Sequence[str]) -> str:
    """The rows whose id is one of the ids; no row for an empty list."""
    if not ids:
        return NOTHING
    quoted = ", ".join(_quote(require_identifier("ids", entry_id)) for entry_id in ids)
    return f"id IN ({quoted})"


def checkpoint_filter(agent: str, session_id: str) -> str:
    """The row of one session of one agent; each is a validated identifier."""
    return (
        f"agent = {_quote(require_identifier('agent', agent))} "
        f"AND session_id = {_quote(require_identifier('session_id', session_id))}"
    )


def _quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"
