"""Starting activity and writing records."""

import json
import logging
import os
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from dataclasses import fields
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.activity.recorder import Activity, start_activity
from agent_pfc.core.common.activity import ActivityLevel, ActivityRecord
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import LoggingSettings
from agent_pfc.core.locations import layout
from agent_pfc.core.locations.layout import current_locations

FIELDS = [field.name for field in fields(ActivityRecord)]
SOURCE = Path(__file__).parents[1] / "src"

Start = Callable[..., Activity]


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    return tmp_path / "logs"


@pytest.fixture
def start(directory: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Start]:
    """start_activity on a root logger without the test runner's handlers."""
    root = logging.getLogger()
    level = root.level
    started: list[Activity] = []

    def begin(process: str = "worker", **settings: Any) -> Activity:
        # The runner adds its handlers again for each phase of a test.
        if not started:
            monkeypatch.setattr(root, "handlers", [])
            root.setLevel(logging.WARNING)
        settings.setdefault("directory", str(directory))
        activity = start_activity(process, LoggingSettings(**settings))
        started.append(activity)
        return activity

    yield begin
    for activity in started:
        activity.close()
    root.setLevel(level)


def _lines(directory: Path) -> list[dict[str, str]]:
    return [
        json.loads(line)
        for path in sorted(directory.iterdir())
        for line in path.read_text("utf-8").split("\n")[:-1]
    ]


def _brief(directory: Path) -> list[tuple[str, str, str]]:
    return [
        (line["level"], line["event"], line["message"]) for line in _lines(directory)
    ]


def test_an_own_record_has_exactly_the_contracts_fields(
    directory: Path, start: Start
) -> None:
    before = datetime.now().astimezone()
    start().record(ActivityLevel.INFO, "started", "The worker started, 100% %s.")
    (line,) = _lines(directory)
    assert list(line) == FIELDS
    at = datetime.fromisoformat(line.pop("at"))
    assert at.utcoffset() is not None
    assert before - timedelta(seconds=1) <= at <= datetime.now().astimezone()
    assert line == {
        "process": "worker",
        "level": "info",
        "event": "started",
        "message": "The worker started, 100% %s.",
    }


def test_another_librarys_messages_have_the_same_shape(
    directory: Path, start: Start
) -> None:
    start()
    library = logging.getLogger("some.library")
    library.info("read %d of %s", 2, "three", extra={"private": "secret"})
    library.critical("broken")
    library.log(35, "between")
    logging.getLogger().warning({"key": "value"})
    assert all(list(line) == FIELDS for line in _lines(directory))
    assert _brief(directory) == [
        ("info", "some.library", "read 2 of three"),
        ("error", "some.library", "broken"),
        ("warning", "some.library", "between"),
        ("warning", "root", "{'key': 'value'}"),
    ]
    assert "secret" not in str(_lines(directory))


class _PrivateError(Exception):
    pass


def test_an_exception_adds_its_type_and_places_without_its_text(
    directory: Path, start: Start
) -> None:
    start()
    secret = "sec" + "ret"
    try:
        raise _PrivateError(secret)
    except _PrivateError:
        logging.getLogger("some.library").exception("failed", stack_info=True)
    try:
        raise ValueError(secret) from KeyError(secret)
    except ValueError:
        logging.getLogger("some.library").exception("again")
    logging.getLogger("some.library").error("unraised", exc_info=KeyError(secret))
    # With no exception to add, on purpose.
    logging.getLogger("some.library").error("none", exc_info=True)  # noqa: LOG014
    first, second, unraised, none = _lines(directory)
    assert list(first) == FIELDS
    place = f"{__file__}:"
    assert first["message"].startswith(f"failed [{__name__}._PrivateError at {place}")
    assert " in test_an_exception_adds_its_type_and_places" in first["message"]
    assert second["message"].startswith(f"again [ValueError at {place}")
    assert unraised["message"] == "unraised [KeyError]"
    assert none["message"] == "none"
    assert secret not in str(_lines(directory))


def test_line_breaks_and_non_latin_text_stay_on_one_line(
    directory: Path, start: Start
) -> None:
    message = "one\ntwo\r  দুই 二 \udcff"
    start().record(ActivityLevel.ERROR, "odd", message)
    (path,) = directory.iterdir()
    assert len(path.read_bytes().splitlines()) == 1
    assert _lines(directory)[0]["message"] == message


@pytest.mark.parametrize("level", list(ActivityLevel))
def test_records_below_the_set_level_are_left_out(
    directory: Path, start: Start, level: ActivityLevel
) -> None:
    activity = start(level=level)
    for each in ActivityLevel:
        activity.record(each, f"own-{each}", "")
        logging.getLogger("some.library").log(
            logging.getLevelNamesMapping()[each.upper()], each
        )
    kept = list(ActivityLevel)[list(ActivityLevel).index(level) :]
    assert [line["level"] for line in _lines(directory)] == [
        each for each in kept for _ in range(2)
    ]


@pytest.mark.parametrize(
    "process",
    ["", "Worker", "1worker", "-worker", "work er", "worker_1", "../w", "w\n", None],
)
def test_a_process_name_of_the_wrong_form_fails(directory: Path, process: Any) -> None:
    settings = LoggingSettings(directory=str(directory))
    handlers = list(logging.getLogger().handlers)
    assert_invalid("process", lambda: start_activity(process, settings))
    assert logging.getLogger().handlers == handlers
    assert not directory.exists()


def test_a_message_that_cannot_be_formatted_does_not_stop_the_process(
    directory: Path, start: Start, capsys: pytest.CaptureFixture[str]
) -> None:
    activity = start()
    logging.getLogger("some.library").warning("%d", "not a number")
    activity.record(ActivityLevel.INFO, "next", "")
    assert _brief(directory) == [("info", "next", "")]
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.count("--- Logging error ---") == 1


@pytest.mark.parametrize("level", ["info", "verbose", None, 20])
def test_a_record_with_an_unknown_level_fails(
    directory: Path, start: Start, level: Any
) -> None:
    activity = start()
    assert_invalid("level", lambda: activity.record(level, "event", ""))
    assert _lines(directory) == []


@pytest.mark.parametrize(
    ("field", "event", "message"),
    [
        ("event", "", "text"),
        ("event", " \t", "text"),
        ("event", None, "text"),
        ("event", 5, "text"),
        ("event", "a\0b", "text"),
        ("event", "a\udcff", "text"),
        ("message", "event", None),
        ("message", "event", 5),
        ("message", "event", b"text"),
    ],
)
@pytest.mark.parametrize("level", [ActivityLevel.DEBUG, ActivityLevel.ERROR])
@pytest.mark.parametrize("closed", [False, True])
def test_record_rejects_an_unusable_event_and_a_message_that_is_not_text(
    directory: Path,
    start: Start,
    capsys: pytest.CaptureFixture[str],
    field: str,
    event: Any,
    message: Any,
    level: ActivityLevel,
    closed: bool,
) -> None:
    # The set level is info, so a debug record is below it.
    activity = start()
    if closed:
        activity.close()
    assert_invalid(field, lambda: activity.record(level, event, message))
    assert _lines(directory) == []
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("name", [" ", "\t\n", "a\0b", "lib\udcff"])
def test_a_library_logger_with_an_unusable_name_is_recorded_as_unnamed(
    directory: Path, start: Start, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    start()
    logging.getLogger(name).warning("kept %s", "whole")
    assert _brief(directory) == [("warning", "unnamed", "kept whole")]
    assert capsys.readouterr() == ("", "")


def test_nothing_is_written_to_standard_output(
    directory: Path, start: Start, capsys: pytest.CaptureFixture[str]
) -> None:
    activity = start(level=ActivityLevel.DEBUG)
    activity.record(ActivityLevel.ERROR, "failed", "")
    logging.getLogger("some.library").error("failed")
    activity.close()
    assert capsys.readouterr() == ("", "")


def test_two_processes_write_the_same_shape_into_one_directory(
    directory: Path,
) -> None:
    # Each says it is ready and waits for the other, so that both write at once.
    program = """
import logging, sys
from agent_pfc.core.activity.recorder import start_activity
from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.settings import LoggingSettings

directory, process = sys.argv[1:]
activity = start_activity(process, LoggingSettings(directory=directory))
print("ready", flush=True)
assert sys.stdin.readline() == "go\\n"
for number in range(500):
    activity.record(ActivityLevel.INFO, "own", str(number))
    logging.getLogger("some.library").warning("%d", number)
activity.close()
"""
    environment = {**os.environ, "PYTHONPATH": str(SOURCE)}
    running = [
        subprocess.Popen(
            [sys.executable, "-c", program, str(directory), process],
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for process in ["server", "worker"]
    ]
    # A process that hangs is killed, which ends the reads below.
    def stop() -> None:
        for each in running:
            each.kill()

    limit = threading.Timer(60, stop)
    limit.start()
    try:
        for each in running:
            assert each.stdout is not None
            assert each.stdout.readline() == "ready\n"
        for each in running:
            assert each.stdin is not None
            each.stdin.write("go\n")
            each.stdin.flush()
        for each in running:
            assert each.communicate(timeout=60) == ("", "")
            assert each.returncode == 0
    finally:
        limit.cancel()
    lines = _lines(directory)
    assert all(list(line) == FIELDS for line in lines)
    assert [(line["process"], line["event"], line["message"]) for line in lines] == [
        (process, event, str(number))
        for process in ["server", "worker"]
        for number in range(500)
        for event in ["own", "some.library"]
    ]
    assert len(list(directory.iterdir())) == 2


def test_another_librarys_warning_reaches_standard_error_while_files_fail(
    directory: Path, start: Start, capsys: pytest.CaptureFixture[str]
) -> None:
    directory.touch()
    activity = start()
    library = logging.getLogger("some.library")
    library.info("dropped")
    library.warning("copied %s", "as written")
    activity.record(ActivityLevel.ERROR, "failed", "ours")
    output = capsys.readouterr()
    assert output.out == ""
    notice, *lines = output.err.split("\n")[:-1]
    assert "cannot write activity logs" in notice
    records = [json.loads(line) for line in lines]
    assert all(list(record) == FIELDS for record in records)
    assert [(each["event"], each["message"]) for each in records] == [
        ("some.library", "copied as written"),
        ("failed", "ours"),
    ]


@pytest.mark.parametrize("level", [ActivityLevel.DEBUG, ActivityLevel.ERROR])
def test_close_removes_only_what_start_activity_added(
    directory: Path, start: Start, level: ActivityLevel
) -> None:
    root = logging.getLogger()
    activity = start(level=level)
    others = logging.NullHandler()
    root.addHandler(others)
    assert len(root.handlers) == 2
    # The root logger's level is only ever lowered.
    assert root.level == (logging.DEBUG if level == "debug" else logging.WARNING)
    activity.close()
    activity.close()
    assert root.handlers == [others]
    assert root.level == logging.WARNING
    activity.record(ActivityLevel.ERROR, "late", "")
    logging.getLogger("some.library").error("late")
    assert _lines(directory) == []


def test_close_keeps_a_level_set_by_someone_else(start: Start) -> None:
    activity = start(level=ActivityLevel.DEBUG)
    logging.getLogger().setLevel(logging.ERROR)
    activity.close()
    assert logging.getLogger().level == logging.ERROR


def test_the_size_limit_and_days_kept_come_from_the_settings(
    directory: Path, start: Start
) -> None:
    directory.mkdir()
    today = datetime.now().astimezone().date()
    old = directory / f"worker-{today - timedelta(days=2)}-1.jsonl"
    kept = directory / f"worker-{today - timedelta(days=1)}-1.jsonl"
    old.touch()
    kept.touch()
    activity = start(max_size_mb=1, keep_days=2)
    for size in [600_000, 300_000, 600_000]:
        activity.record(ActivityLevel.INFO, "large", "a" * size)
    assert not old.exists()
    assert kept.exists()
    written = [path for path in directory.iterdir() if path != kept]
    assert sorted(len(path.read_text().splitlines()) for path in written) == [1, 2]


@pytest.mark.parametrize("cause", ["home", "temporary folder"])
def test_an_explicit_directory_starts_when_no_temporary_folder_is_found(
    directory: Path,
    start: Start,
    monkeypatch: pytest.MonkeyPatch,
    cause: str,
) -> None:
    if cause == "home":
        monkeypatch.setattr(Path, "home", lambda: Path("relative"))
    else:
        monkeypatch.setattr(os, "access", lambda *args, **kwargs: False)
    with pytest.raises(Failure):
        current_locations()
    start().record(ActivityLevel.INFO, "started", "")
    assert [line["event"] for line in _lines(directory)] == ["started"]


@pytest.mark.parametrize("default", [True, False])
def test_only_the_default_directory_also_checks_the_folder_above(
    tmp_path: Path,
    start: Start,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    default: bool,
) -> None:
    # The default folder is moved here, away from the real temporary folder.
    monkeypatch.setattr(layout, "_temporary_candidates", lambda home: iter([tmp_path]))
    target = tmp_path / "target"
    target.mkdir()
    own = Path(current_locations().log_dir).parent
    if hasattr(os, "geteuid"):
        assert own == tmp_path / f".agent-pfc-{os.geteuid()}"
    above = own if default else tmp_path / "mine"
    above.symlink_to(target, target_is_directory=True)
    directory = above / "logs"
    assert (str(directory) == str(current_locations().log_dir)) is default
    start(directory=str(directory)).record(ActivityLevel.INFO, "started", "")
    if default:
        assert "is a link" in capsys.readouterr().err
        assert list(target.iterdir()) == []
    else:
        assert capsys.readouterr().err == ""
        assert len(_lines(target / "logs")) == 1


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_closing_in_the_opposite_order_restores_the_root_level(
    start: Start, order: tuple[int, int]
) -> None:
    activities = [
        start(level=ActivityLevel.INFO),
        start("server", level=ActivityLevel.DEBUG),
    ]
    root = logging.getLogger()
    assert root.level == logging.DEBUG
    activities[order[0]].close()
    # Never above what the one still open needs.
    still_open = [logging.INFO, logging.DEBUG][order[1]]
    assert root.level == still_open
    activities[order[1]].close()
    assert root.level == logging.WARNING


def test_a_level_set_by_someone_else_is_kept_when_another_activity_starts(
    start: Start,
) -> None:
    first = start(level=ActivityLevel.DEBUG)
    root = logging.getLogger()
    root.setLevel(logging.ERROR)
    second = start("server", level=ActivityLevel.INFO)
    # Lowered again to what the first, still open, needs.
    assert root.level == logging.DEBUG
    second.close()
    assert root.level == logging.DEBUG
    first.close()
    assert root.level == logging.ERROR
