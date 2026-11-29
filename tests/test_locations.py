"""Where agent-pfc's files are."""

import builtins
import io
import os
import sys
import tempfile
from dataclasses import fields
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.locations import Locations
from agent_pfc.core.locations.layout import current_locations, locate


@pytest.mark.parametrize(
    ("home", "temp"),
    [
        (PurePosixPath("/home/ann"), PurePosixPath("/tmp")),
        (
            PureWindowsPath("C:/Users/ann"),
            PureWindowsPath("C:/Users/ann/AppData/Local/Temp"),
        ),
    ],
)
def test_locations_are_under_the_home_and_temporary_folders(
    home: PurePath, temp: PurePath
) -> None:
    found = locate(home, temp)
    assert found == Locations(
        config_file=home / ".agent-pfc" / "config.toml",
        data_dir=home / ".agent-pfc" / "data",
        model_dir=home / ".agent-pfc" / "models",
        log_dir=temp / ".agent-pfc" / "logs",
    )
    for field in fields(found):
        assert type(getattr(found, field.name)) is type(home)


def test_location_fields_are_the_contracts() -> None:
    names = [field.name for field in fields(Locations)]
    assert names == ["config_file", "data_dir", "model_dir", "log_dir"]


@pytest.mark.parametrize(
    ("variables", "chosen"),
    [
        ({"TMPDIR": "/first", "TEMP": "/second", "TMP": "/third"}, "/first"),
        ({"TEMP": "/second", "TMP": "/third"}, "/second"),
        ({"TMPDIR": "", "TMP": "/third"}, "/third"),
    ],
)
def test_current_locations_use_this_platforms_folders(
    monkeypatch: pytest.MonkeyPatch, variables: dict[str, str], chosen: str
) -> None:
    _set_temporary_variables(monkeypatch, variables)
    assert current_locations() == locate(Path.home(), Path(chosen))


@pytest.mark.parametrize(
    ("platform", "under_home", "folder"),
    [
        ("linux", False, "/tmp"),
        ("darwin", False, "/tmp"),
        ("win32", True, "AppData/Local/Temp"),
    ],
)
def test_without_a_variable_the_platforms_usual_folder_is_used(
    monkeypatch: pytest.MonkeyPatch, platform: str, under_home: bool, folder: str
) -> None:
    _set_temporary_variables(monkeypatch, {})
    monkeypatch.setattr(sys, "platform", platform)
    temp = Path.home() / folder if under_home else Path(folder)
    assert current_locations() == locate(Path.home(), temp)


@pytest.mark.parametrize("variables", [{}, {"TMPDIR": "/no/such/folder"}])
def test_finding_the_current_locations_opens_and_creates_nothing(
    monkeypatch: pytest.MonkeyPatch, variables: dict[str, str]
) -> None:
    def touched(*args: object, **kwargs: object) -> None:
        raise AssertionError("the file system was written or read")

    _set_temporary_variables(monkeypatch, variables)
    # An unset cache is what makes the standard library write its probe file.
    monkeypatch.setattr(tempfile, "tempdir", None)
    with monkeypatch.context() as patch:
        for module, name in [
            (os, "open"),
            (os, "mkdir"),
            (io, "open"),
            (builtins, "open"),
        ]:
            patch.setattr(module, name, touched)
        current_locations()


@pytest.mark.parametrize("error", [RuntimeError("no home"), OSError("no home")])
def test_an_unknown_home_fails(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def unknown() -> Path:
        raise error

    monkeypatch.setattr(Path, "home", unknown)
    _assert_invalid_configuration()


@pytest.mark.parametrize("name", ["TMPDIR", "TEMP", "TMP"])
def test_a_relative_temporary_variable_fails_and_nothing_is_created(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    monkeypatch.chdir(tmp_path)
    _set_temporary_variables(monkeypatch, {name: "relative"})
    _assert_invalid_configuration()
    assert list(tmp_path.iterdir()) == []


def test_a_relative_folder_fails_and_nothing_is_created(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "home", lambda: Path("relative"))
    _assert_invalid_configuration()
    absolute = PurePosixPath("/tmp")
    relative = PurePosixPath("relative")
    assert_invalid("config_file", lambda: locate(relative, absolute))
    assert_invalid("log_dir", lambda: locate(absolute, relative))
    assert list(tmp_path.iterdir()) == []


def test_locating_creates_nothing(tmp_path: Path) -> None:
    locate(tmp_path, tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("value", ["/tmp", None])
def test_a_location_that_is_not_a_path_is_rejected(value: object) -> None:
    path = PurePosixPath("/tmp")
    assert_invalid(
        "data_dir",
        lambda: Locations(
            config_file=path,
            data_dir=value,  # type: ignore[arg-type]
            model_dir=path,
            log_dir=path,
        ),
    )


def _set_temporary_variables(
    monkeypatch: pytest.MonkeyPatch, variables: dict[str, str]
) -> None:
    for name in ["TMPDIR", "TEMP", "TMP"]:
        monkeypatch.delenv(name, raising=False)
    for name, value in variables.items():
        monkeypatch.setenv(name, value)


def _assert_invalid_configuration() -> None:
    with pytest.raises(Failure) as raised:
        current_locations()
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
