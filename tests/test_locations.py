"""Where agent-pfc's files are."""

import builtins
import io
import os
import sys
import tempfile
from dataclasses import fields, replace
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.locations import Locations
from agent_pfc.core.locations import layout
from agent_pfc.core.locations.layout import current_locations, locate

posix_only = pytest.mark.skipif(
    not hasattr(os, "geteuid"), reason="the home folder is found differently"
)
USUAL = [Path("/tmp"), Path("/var/tmp"), Path("/usr/tmp")]


@pytest.fixture
def no_usual_folders(monkeypatch: pytest.MonkeyPatch) -> None:
    """None of the usual folders can be used, so the variables are reached."""
    usable = layout._is_usable
    monkeypatch.setattr(
        layout, "_is_usable", lambda folder: folder not in USUAL and usable(folder)
    )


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
    ("home", "temp"),
    [
        (PurePosixPath("/home/ann"), PurePosixPath("/tmp")),
        (PureWindowsPath("C:/Users/ann"), PureWindowsPath("C:/Temp")),
    ],
)
def test_a_user_id_names_the_temporary_subfolder_and_nothing_else(
    home: PurePath, temp: PurePath
) -> None:
    without = locate(home, temp)
    for user_id in [0, 501]:
        assert locate(home, temp, user_id) == replace(
            without, log_dir=temp / f".agent-pfc-{user_id}" / "logs"
        )


@pytest.mark.parametrize("user_id", [4321, None])
def test_current_locations_pass_the_user_id_only_where_the_platform_has_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, user_id: int | None
) -> None:
    _only_candidate(monkeypatch, tmp_path)
    if user_id is None:
        monkeypatch.delattr(os, "geteuid", raising=False)
    else:
        monkeypatch.setattr(os, "geteuid", lambda: user_id, raising=False)
    assert current_locations() == locate(Path.home(), tmp_path, user_id)


@pytest.mark.parametrize("error", [RuntimeError("no home"), OSError("no home")])
def test_an_undeterminable_home_fails(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def unknown() -> Path:
        raise error

    monkeypatch.setattr(Path, "home", unknown)
    _assert_invalid_configuration("home folder")


@pytest.mark.parametrize("home", ["", "relative", "/", "//", "/.", "/tmp/.."])
def test_an_empty_relative_or_root_home_fails_and_nothing_is_created(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, home: str
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "home", lambda: Path(home))
    _assert_invalid_configuration("home folder")
    assert list(tmp_path.iterdir()) == []


@posix_only
def test_an_empty_home_variable_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", "")
    _assert_invalid_configuration("home folder")


@posix_only
def test_an_unset_home_variable_uses_the_systems_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("HOME", raising=False)
    recorded = Path.home()
    assert current_locations().config_file == recorded / ".agent-pfc" / "config.toml"


@pytest.mark.usefixtures("no_usual_folders")
@pytest.mark.parametrize(
    ("names", "chosen"),
    [
        (["TMPDIR", "TEMP", "TMP"], "TMPDIR"),
        (["TEMP", "TMP"], "TEMP"),
        (["TMP"], "TMP"),
    ],
)
def test_the_first_usable_temporary_variable_is_chosen(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, names: list[str], chosen: str
) -> None:
    for name in names:
        (tmp_path / name).mkdir()
    _set_temporary_variables(
        monkeypatch, {name: str(tmp_path / name) for name in names}
    )
    assert _temporary_parent() == tmp_path / chosen


@pytest.mark.usefixtures("no_usual_folders")
@pytest.mark.parametrize(
    "kind", ["empty", "relative", "missing", "file", "unexaminable"]
)
def test_an_unusable_temporary_variable_is_skipped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, kind: str
) -> None:
    monkeypatch.chdir(tmp_path)
    usable = tmp_path / "usable"
    usable.mkdir()
    (tmp_path / "relative").mkdir()
    (tmp_path / "file").touch()
    unusable = {
        "empty": "",
        "relative": "relative",
        "missing": str(tmp_path / "missing"),
        "file": str(tmp_path / "file"),
        "unexaminable": str(tmp_path / "relative"),
    }[kind]
    if kind == "unexaminable":
        is_dir = Path.is_dir

        def refused(path: Path) -> bool:
            if str(path) == unusable:
                raise PermissionError(13, "Permission denied", str(path))
            return is_dir(path)

        monkeypatch.setattr(Path, "is_dir", refused)
    _set_temporary_variables(monkeypatch, {"TMPDIR": unusable, "TEMP": str(usable)})
    assert _temporary_parent() == usable
    assert not (tmp_path / "missing").exists()


@pytest.mark.usefixtures("no_usual_folders")
@posix_only
@pytest.mark.skipif(
    getattr(os, "geteuid", lambda: 1)() == 0, reason="this user can write anywhere"
)
@pytest.mark.parametrize("mode", [0o500, 0o600, 0o000])
def test_a_temporary_folder_that_cannot_be_written_in_is_skipped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mode: int
) -> None:
    closed, usable = tmp_path / "closed", tmp_path / "usable"
    closed.mkdir()
    usable.mkdir()
    closed.chmod(mode)
    _set_temporary_variables(monkeypatch, {"TMPDIR": str(closed), "TMP": str(usable)})
    try:
        assert _temporary_parent() == usable
    finally:
        closed.chmod(0o700)


@pytest.mark.parametrize(
    ("platform", "order"),
    [
        ("linux", ["/tmp", "/var/tmp", "/usr/tmp", "/first", "/second", "/third"]),
        ("darwin", ["/tmp", "/var/tmp", "/usr/tmp", "/first", "/second", "/third"]),
        (
            "win32",
            [
                "/first",
                "/second",
                "/third",
                "~/AppData/Local/Temp",
                "/windows/Temp",
                "C:/Temp",
                "C:/Tmp",
            ],
        ),
    ],
)
def test_the_usual_folders_come_before_the_variables_except_on_windows(
    monkeypatch: pytest.MonkeyPatch, platform: str, order: list[str]
) -> None:
    home = Path.home()
    expected = [
        home / each[2:] if each.startswith("~/") else Path(each) for each in order
    ]
    tried: list[Path] = []

    def none_is_usable(folder: Path) -> bool:
        tried.append(folder)
        return False

    _set_temporary_variables(
        monkeypatch, {"TMPDIR": "/first", "TEMP": "/second", "TMP": "/third"}
    )
    monkeypatch.setenv("SystemRoot", "/windows")
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(layout, "_is_usable", none_is_usable)
    _assert_invalid_configuration("temporary folder")
    assert tried == expected


@posix_only
def test_a_usual_folder_wins_over_a_variable_naming_another(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _set_temporary_variables(
        monkeypatch, {name: str(tmp_path) for name in ["TMPDIR", "TEMP", "TMP"]}
    )
    assert _temporary_parent() == Path("/tmp")


@pytest.mark.parametrize("usable", USUAL)
def test_an_unusable_usual_folder_gives_way_to_the_next(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, usable: Path
) -> None:
    _set_temporary_variables(monkeypatch, {"TMPDIR": str(tmp_path)})
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(layout, "_is_usable", lambda folder: folder == usable)
    assert _temporary_parent() == usable


@pytest.mark.parametrize("variables", [{}, {"TMPDIR": "/no/such/folder"}])
def test_no_usable_temporary_folder_fails(
    monkeypatch: pytest.MonkeyPatch, variables: dict[str, str]
) -> None:
    _set_temporary_variables(monkeypatch, variables)
    monkeypatch.setattr(os, "access", lambda *args, **kwargs: False)
    _assert_invalid_configuration("TMPDIR, TEMP, TMP")


@pytest.mark.parametrize("variables", [{}, {"TMPDIR": "/no/such/folder"}])
def test_finding_the_current_locations_writes_and_creates_nothing(
    monkeypatch: pytest.MonkeyPatch, variables: dict[str, str]
) -> None:
    def touched(*args: object, **kwargs: object) -> None:
        raise AssertionError("a file was opened or a folder made")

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


def test_a_relative_folder_cannot_be_located() -> None:
    absolute = PurePosixPath("/tmp")
    relative = PurePosixPath("relative")
    assert_invalid("config_file", lambda: locate(relative, absolute))
    assert_invalid("log_dir", lambda: locate(absolute, relative))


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


def _only_candidate(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    monkeypatch.setattr(layout, "_temporary_candidates", lambda home: iter([folder]))


def _temporary_parent() -> Path:
    """The temporary folder the current logs are under."""
    return Path(current_locations().log_dir).parents[1]


def _assert_invalid_configuration(about: str) -> None:
    with pytest.raises(Failure) as raised:
        current_locations()
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION
    assert about in raised.value.message
