"""The one place where the library's errors become the store's own.

Every call into LanceDB goes through `guarded`, so a caller sees a backend_failed
Failure with the library's error as its cause, and never the library's own types.
"""

from collections.abc import Callable
from typing import Any

from agent_pfc.core.common.failures import Failure, FailureKind


def guarded[T](what: str, action: Callable[[], T]) -> T:
    """Run `action`; a library error becomes backend_failed naming `what`."""
    try:
        return action()
    except Failure:
        raise
    except Exception as error:
        raise Failure(
            FailureKind.BACKEND_FAILED, f"{what} could not be read or written"
        ) from error


def table_names(database: Any) -> set[str]:
    """Every table of the database: the library lists them a page at a time."""
    names: set[str] = set()
    token: str | None = None
    while True:
        page = database.list_tables(page_token=token)
        names.update(page.tables)
        token = page.page_token
        if not token:
            return names
