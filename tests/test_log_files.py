"""Dated, size-limited activity files."""

import logging
import os
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from agent_pfc.core.activity.files import DatedFileHandler

TODAY = datetime.now().astimezone().date()
PID = os.getpid()


def _handler(
    directory: Path,
    process: str = "worker",
    *,
    max_bytes: int = 1000,
    keep_days: int = 7,
    above: Path | None = None,
) -> DatedFileHandler:
    return DatedFileHandler(
        directory, process, max_bytes=max_bytes, keep_days=keep_days, above=above
    )


def _emit(handler: DatedFileHandler, message: object, day: date = TODAY) -> None:
    record = logging.LogRecord("test", logging.INFO, __file__, 1, message, None, None)
    record.created = datetime.combine(day, time(12)).timestamp()
    handler.handle(record)


def _name(day: date = TODAY, number: str = "", process: str = "worker") -> str:
    return f"{process}-{day.isoformat()}-{PID}{number}.jsonl"


def _files(directory: Path) -> dict[str, str]:
    return {path.name: path.read_text("utf-8") for path in directory.iterdir()}


def test_a_file_is_named_by_process_date_and_process_id(tmp_path: Path) -> None:
    directory = tmp_path / "a" / "logs"
    handler = _handler(directory)
    _emit(handler, "one")
    _emit(handler, "två")
    assert _files(directory) == {_name(): "one\ntvå\n"}


def test_the_size_limit_starts_a_numbered_file(tmp_path: Path) -> None:
    handler = _handler(tmp_path, max_bytes=8)
    for message in ["aaa", "bbb", "ccc", "ddd", "eee"]:
        _emit(handler, message)
    assert _files(tmp_path) == {
        _name(): "aaa\nbbb\n",
        _name(number="-1"): "ccc\nddd\n",
        _name(number="-2"): "eee\n",
    }


def test_the_size_limit_counts_bytes(tmp_path: Path) -> None:
    handler = _handler(tmp_path, max_bytes=6)
    _emit(handler, "åå")
    _emit(handler, "a")
    assert _files(tmp_path) == {_name(): "åå\n", _name(number="-1"): "a\n"}


def test_an_oversized_line_is_written_whole(tmp_path: Path) -> None:
    handler = _handler(tmp_path, max_bytes=4)
    _emit(handler, "first long line")
    _emit(handler, "second long line")
    assert _files(tmp_path) == {
        _name(): "first long line\n",
        _name(number="-1"): "second long line\n",
    }


def test_a_later_handler_continues_after_the_full_files(tmp_path: Path) -> None:
    for message in ["aaa", "bbb", "ccc"]:
        _emit(_handler(tmp_path, max_bytes=4), message)
    assert _files(tmp_path) == {
        _name(): "aaa\n",
        _name(number="-1"): "bbb\n",
        _name(number="-2"): "ccc\n",
    }


def test_a_new_date_starts_a_new_file(tmp_path: Path) -> None:
    handler = _handler(tmp_path, max_bytes=4)
    tomorrow = TODAY + timedelta(days=1)
    _emit(handler, "aaa")
    _emit(handler, "bbb")
    _emit(handler, "ccc", tomorrow)
    assert _files(tmp_path) == {
        _name(): "aaa\n",
        _name(number="-1"): "bbb\n",
        _name(tomorrow): "ccc\n",
    }


def _old(days: int, number: str = "", process: str = "worker") -> str:
    day = TODAY - timedelta(days=days)
    return f"{process}-{day.isoformat()}-1{number}.jsonl"


def test_starting_removes_only_old_files_of_the_same_process(tmp_path: Path) -> None:
    removed = [_old(8), _old(400, "-3")]
    kept = [
        _old(7),
        _old(0),
        _old(30, process="server"),
        _old(30, process="worker-2"),
        _old(30, process="old-worker"),
        "worker-2000-99-99-1.jsonl",
        "worker-2000-01-01.jsonl",
        "worker-2000-01-01-1.jsonl.bak",
        "notes.txt",
    ]
    for name in removed + kept:
        (tmp_path / name).touch()
    _handler(tmp_path)
    assert sorted(_files(tmp_path)) == sorted(kept)


def test_a_new_date_removes_files_that_have_become_old(tmp_path: Path) -> None:
    (tmp_path / _old(7)).touch()
    (tmp_path / _old(7, process="server")).touch()
    handler = _handler(tmp_path)
    _emit(handler, "one")
    assert (tmp_path / _old(7)).exists()
    tomorrow = TODAY + timedelta(days=1)
    _emit(handler, "two", tomorrow)
    assert sorted(_files(tmp_path)) == sorted(
        [_old(7, process="server"), _name(), _name(tomorrow)]
    )


def test_cleanup_carries_on_past_a_file_it_cannot_delete(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A directory with a file's name cannot be unlinked.
    stuck = [_old(20), _old(40)]
    for name in stuck:
        (tmp_path / name).mkdir()
    (tmp_path / _old(30)).touch()
    handler = _handler(tmp_path)
    _emit(handler, "one")
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted([*stuck, _name()])
    assert capsys.readouterr() == ("", "")


def _assert_reported_once(
    capsys: pytest.CaptureFixture[str], directory: Path, reason: str
) -> None:
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.count("\n") == 1, output.err
    assert output.err.startswith(
        f"agent-pfc: cannot write activity logs in {directory}: "
    )
    assert reason in output.err


def test_a_directory_that_cannot_be_made_is_reported_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "file").write_text("kept")
    directory = tmp_path / "file" / "logs"
    handler = _handler(directory)
    _emit(handler, "one")
    _emit(handler, "two")
    _assert_reported_once(capsys, directory, "file")
    assert _files(tmp_path) == {"file": "kept"}


def test_a_file_that_cannot_be_written_is_reported_once_and_retried(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A directory where the file belongs cannot be opened for writing.
    blocked = tmp_path / _name()
    blocked.mkdir()
    handler = _handler(tmp_path, max_bytes=10**9)
    _emit(handler, "one")
    _emit(handler, "two")
    _assert_reported_once(capsys, tmp_path, _name())
    blocked.rmdir()
    _emit(handler, "three")
    assert _files(tmp_path) == {_name(): "three\n"}


@pytest.mark.parametrize("linked", ["directory", "above"])
def test_a_linked_folder_is_reported_once_and_left_untouched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], linked: str
) -> None:
    target = tmp_path / "target"
    target.mkdir()
    above = tmp_path / ".agent-pfc"
    directory = above / "logs"
    if linked == "above":
        above.symlink_to(target, target_is_directory=True)
    else:
        above.mkdir()
        directory.symlink_to(target, target_is_directory=True)
    (target / _old(30)).touch()
    handler = _handler(directory, above=above)
    _emit(handler, "one")
    _emit(handler, "two")
    _assert_reported_once(capsys, directory, "is a link")
    # Nothing is made, written or deleted through the link.
    assert [path.name for path in target.iterdir()] == [_old(30)]


def test_a_dangling_link_is_reported_and_its_target_not_made(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = tmp_path / "logs"
    directory.symlink_to(tmp_path / "target", target_is_directory=True)
    _emit(_handler(directory), "one")
    assert capsys.readouterr().err.count("\n") == 1
    assert not (tmp_path / "target").exists()


@pytest.mark.skipif(not hasattr(os, "geteuid"), reason="no owner is recorded")
def test_a_folder_of_another_user_is_reported_once_and_left_untouched(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / _old(30)).touch()
    other = tmp_path.stat().st_uid + 1
    monkeypatch.setattr(os, "geteuid", lambda: other)
    handler = _handler(tmp_path)
    _emit(handler, "one")
    _emit(handler, "two")
    _assert_reported_once(capsys, tmp_path, "belongs to another user")
    assert [path.name for path in tmp_path.iterdir()] == [_old(30)]


def test_without_a_recorded_owner_only_the_link_check_applies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delattr(os, "geteuid", raising=False)
    _emit(_handler(tmp_path), "one")
    assert _files(tmp_path) == {_name(): "one\n"}


def test_a_removed_directory_is_made_again(tmp_path: Path) -> None:
    directory = tmp_path / "a" / "logs"
    handler = _handler(directory)
    _emit(handler, "one")
    (directory / _name()).unlink()
    directory.rmdir()
    directory.parent.rmdir()
    _emit(handler, "two")
    assert _files(directory) == {_name(): "two\n"}


def test_a_missing_standard_error_stops_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "file").touch()
    monkeypatch.setattr("sys.stderr", None)
    _emit(_handler(tmp_path / "file"), "one")


def test_a_message_that_cannot_be_formatted_loses_only_that_record(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    class Unprintable:
        def __str__(self) -> str:
            raise ValueError("no text")

    handler = _handler(tmp_path)
    _emit(handler, Unprintable())
    _emit(handler, "next")
    assert _files(tmp_path) == {_name(): "next\n"}
    assert "Logging error" in capsys.readouterr().err
