"""The wire form of the memory server contract: operations, paths, messages.

Every operation is a POST to its own path, whose first part is the major version
of the contract. A message is a JSON object holding all the fields of its
definition, with the version in the body. The codec of the parts is
contract_codec; this says which messages exist, where they go, and refuses a
message of a version this side cannot understand.
"""

from collections.abc import Mapping
from types import MappingProxyType

from agent_pfc.core.common.contract_codec import decode_value, encode_value
from agent_pfc.core.common.contract_query import (
    CheckpointRequest,
    CheckpointResponse,
    DuplicateCheckRequest,
    DuplicateCheckResponse,
    NamesRequest,
    NamesResponse,
    PhraseQueryRequest,
    PhraseQueryResponse,
)
from agent_pfc.core.common.contract_registry import (
    OverwriteRequest,
    OverwriteResponse,
    RegisterRequest,
    RegisterResponse,
    RemoveRequest,
    RemoveResponse,
    ResolveRequest,
    ResolveResponse,
)
from agent_pfc.core.common.contract_update import UpdateRequest, UpdateResponse
from agent_pfc.core.common.contract_version import CONTRACT_VERSION, ContractVersion
from agent_pfc.core.common.failures import Failure, FailureKind

REQUEST = "request"
RESPONSE = "response"

# Each operation, with the definitions of its request and of its answer.
_OPERATIONS: dict[str, tuple[type, type]] = {
    "register": (RegisterRequest, RegisterResponse),
    "remove": (RemoveRequest, RemoveResponse),
    "overwrite": (OverwriteRequest, OverwriteResponse),
    "resolve": (ResolveRequest, ResolveResponse),
    "query": (PhraseQueryRequest, PhraseQueryResponse),
    "names": (NamesRequest, NamesResponse),
    "duplicate_check": (DuplicateCheckRequest, DuplicateCheckResponse),
    "checkpoint": (CheckpointRequest, CheckpointResponse),
    "update": (UpdateRequest, UpdateResponse),
}

# One POST path for each operation.
OPERATION_PATHS: Mapping[str, str] = MappingProxyType(
    {name: f"/v{CONTRACT_VERSION.major}/{name}" for name in _OPERATIONS}
)

_MESSAGE_TYPES: dict[type, str] = {
    kind: f"{name}.{direction}"
    for name, (request, response) in _OPERATIONS.items()
    for kind, direction in ((request, REQUEST), (response, RESPONSE))
}


def message_name(message: object) -> str:
    """The operation and direction of a message, such as 'register.request'."""
    _type_of(message)
    return _MESSAGE_TYPES[type(message)]


def _type_of(message: object) -> type:
    if type(message) not in _MESSAGE_TYPES:
        raise Failure(FailureKind.INVALID_INPUT, "the value is not a contract message")
    return type(message)


def encode_message(message: object) -> dict[str, object]:
    """The JSON-compatible form of a request or answer, version included."""
    kind = _type_of(message)
    # A message is a dataclass, which encodes as an object.
    encoded = dict(encode_value(message))  # type: ignore[call-overload]
    # Some parts can change after they were checked (an Entry can be retired), so
    # what is sent is checked again: nothing goes out that could not come in.
    decode_value(kind, encoded, "")
    return encoded


def decode_message(operation: str, data: object) -> object:
    """The request or answer that `data` holds for 'register.request' and the like.

    The version is read first: a version this side cannot understand raises
    incompatible_version before anything else is looked at.
    """
    kind = _message_type(operation)
    if not isinstance(data, dict):
        raise Failure(FailureKind.INVALID_INPUT, "message must be an object")
    if "version" not in data:
        raise Failure(FailureKind.INVALID_INPUT, "version is missing")
    sent = decode_value(ContractVersion, data["version"], "version")
    CONTRACT_VERSION.require_compatible(sent)
    return decode_value(kind, data, "")


def _message_type(operation: object) -> type:
    for kind, name in _MESSAGE_TYPES.items():
        if name == operation:
            return kind
    raise Failure(FailureKind.INVALID_INPUT, "operation is not one of the contract's")
