"""The failures modules raise across their boundaries.

Defined in core.utils, which depends on nothing in the project, and named here
for the modules above it.
"""

from agent_pfc.core.utils.failures import Failure, FailureKind

__all__ = ["Failure", "FailureKind"]
