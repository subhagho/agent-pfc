"""Reading the manifest that ships inside this package."""

from importlib.resources import files

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.models.manifest import ModelManifest, parse_manifest

_PACKAGE = "agent_pfc.core.models"
_FILE = "manifest.toml"


def load_packaged_manifest() -> ModelManifest:
    """The manifest of the repo, read from the installed package at runtime."""
    try:
        text = files(_PACKAGE).joinpath(_FILE).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Failure(
            FailureKind.INVALID_CONFIGURATION, "the model manifest cannot be read"
        ) from error
    return parse_manifest(text)
