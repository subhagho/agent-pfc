"""The checks every request and answer of the contract applies to its parts."""

from agent_pfc.core.common.contract_version import ContractVersion
from agent_pfc.core.common.failures import Failure, FailureKind


def require_instance[T](field: str, value: object, kind: type[T]) -> T:
    """The value if it is of that type, otherwise an invalid_input Failure."""
    if not isinstance(value, kind):
        raise Failure(
            FailureKind.INVALID_INPUT, f"{field} must be of type {kind.__name__}"
        )
    return value


def require_version(version: object) -> ContractVersion:
    """The version every request and answer carries."""
    return require_instance("version", version, ContractVersion)
