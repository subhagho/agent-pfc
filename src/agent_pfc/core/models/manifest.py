"""The supported local models and their pins. Reads no file."""

import tomllib
from dataclasses import fields

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry
from agent_pfc.core.common.settings import ModelChoice, ModelMode

_TABLES = "models"
_KEYS = tuple(field.name for field in fields(ManifestEntry))


class ModelManifest:
    """The pins of the supported models, one for each provider, model and file."""

    def __init__(self, entries: tuple[ManifestEntry, ...]) -> None:
        self._pins: dict[tuple[str, str, str | None], ManifestEntry] = {}
        for entry in entries:
            key = (entry.provider, entry.model, entry.file)
            if key in self._pins:
                name = f"{entry.provider}/{entry.model}/{entry.file}"
                raise _invalid(f"the model manifest lists {name} twice")
            self._pins[key] = entry

    def pin_for(self, choice: ModelChoice) -> ManifestEntry:
        """The pin of a local choice; one that is not listed is refused."""
        name = f"{choice.provider}/{choice.model}"
        if choice.mode is not ModelMode.LOCAL:
            raise _invalid(f"{name} is an external model, which has no download")
        entry = self._pins.get((choice.provider, choice.model, choice.file))
        if entry is None:
            raise _invalid(
                f"{name}/{choice.file} is not a supported model: it is not in the "
                "model manifest"
            )
        return entry


def parse_manifest(text: str) -> ModelManifest:
    """The manifest of a TOML text: an array of tables named models.

    A failure names the entry or key at fault and never repeats the text.
    """
    try:
        document = tomllib.loads(text)
    except (ValueError, RecursionError):
        # Not chained: the parser's own error can quote the text.
        raise _invalid("the model manifest is not valid TOML") from None
    for key in document:
        if key != _TABLES:
            raise _invalid(f"the model manifest has an unknown key: {key}")
    tables = document.get(_TABLES, [])
    if not isinstance(tables, list):
        raise _invalid("the model manifest's models must be an array of tables")
    return ModelManifest(
        tuple(_entry(index, table) for index, table in enumerate(tables))
    )


def _entry(index: int, table: object) -> ManifestEntry:
    where = f"{_TABLES}[{index}]"
    if not isinstance(table, dict):
        raise _invalid(f"the model manifest's {where} must be a table")
    for key in table:
        if key not in _KEYS:
            raise _invalid(f"the model manifest's {where} has an unknown key: {key}")
    for key in _KEYS:
        if key not in table:
            raise _invalid(f"the model manifest's {where}.{key} is missing")
    try:
        return ManifestEntry(**table)
    except Failure as failure:
        raise _invalid(f"the model manifest's {where}.{failure.message}") from None


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_CONFIGURATION, message)
