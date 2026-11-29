"""Where agent-pfc keeps its files."""

from dataclasses import dataclass, fields
from pathlib import PurePath

from agent_pfc.core.common.failures import Failure, FailureKind


@dataclass(frozen=True, kw_only=True)
class Locations:
    """The configuration file and the data, model and log folders."""

    # PurePath, so that one platform can describe another's paths.
    config_file: PurePath
    data_dir: PurePath
    model_dir: PurePath
    log_dir: PurePath

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if not isinstance(value, PurePath) or not value.is_absolute():
                raise Failure(
                    FailureKind.INVALID_INPUT,
                    f"{field.name} must be an absolute path",
                )
