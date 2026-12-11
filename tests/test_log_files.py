"""Dated, size-limited activity files."""

import errno
import io
import json
import logging
import os
import stat
import threading
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from agent_pfc.core.activity.files import DatedFileHandler
from agent_pfc.core.activity.formatting import ActivityFormatter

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


def _emit(
    handler: DatedFileHandler,
    message: object,
    day: date = TODAY,
    level: int = logging.INFO,
) -> None:
    record = logging.LogRecord("test", level, __file__, 1, message, None, None)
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
    removed = [_old(7), _old(400, "-3")]
    kept = [
        _old(6),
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
    (tmp_path / _old(6)).touch()
    (tmp_path / _old(6, process="server")).touch()
    handler = _handler(tmp_path)
    _emit(handler, "one")
    assert (tmp_path / _old(6)).exists()
    tomorrow = TODAY + timedelta(days=1)
    _emit(handler, "two", tomorrow)
    assert sorted(_files(tmp_path)) == sorted(
        [_old(6, process="server"), _name(), _name(tomorrow)]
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


def _refuse_to_open(patch: pytest.MonkeyPatch) -> None:
    def refuse(path: Path, *args: object) -> int:
        raise PermissionError(errno.EACCES, "Permission denied", str(path))

    patch.setattr(os, "open", refuse)


def test_a_file_that_cannot_be_written_is_reported_once_and_retried(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = _handler(tmp_path, max_bytes=10**9)
    with monkeypatch.context() as patch:
        _refuse_to_open(patch)
        _emit(handler, "one")
        _emit(handler, "two")
    _assert_reported_once(capsys, tmp_path, _name())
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


def test_while_files_cannot_be_written_warnings_and_errors_go_to_standard_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = _handler(tmp_path, max_bytes=10**9)
    handler.setFormatter(ActivityFormatter("worker"))
    levels = [
        logging.DEBUG,
        logging.INFO,
        logging.WARNING - 5,
        logging.WARNING,
        logging.ERROR,
        logging.CRITICAL,
    ]
    with monkeypatch.context() as patch:
        _refuse_to_open(patch)
        for level in levels:
            _emit(handler, f"দুই\n\udcff {level}", level=level)
    output = capsys.readouterr()
    notice, *lines = output.err.split("\n")[:-1]
    assert output.out == ""
    assert notice.startswith("agent-pfc: cannot write activity logs in ")
    assert [json.loads(line)["message"] for line in lines] == [
        f"দুই\n\udcff {level}" for level in levels[3:]
    ]
    assert [json.loads(line)["level"] for line in lines] == [
        "warning",
        "error",
        "error",
    ]
    # The same record gives the same line in a file once there is one again.
    _emit(handler, f"দুই\n\udcff {logging.WARNING}", level=logging.WARNING)
    assert _files(tmp_path) == {_name(): f"{lines[0]}\n"}
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("at_start", [True, False])
def test_a_failure_is_reported_once_and_again_after_a_recovery(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], at_start: bool
) -> None:
    directory = tmp_path / "logs"
    if at_start:
        directory.touch()
    handler = _handler(directory, max_bytes=10**9)
    if not at_start:
        _emit(handler, "written")
        (directory / _name()).unlink()
        directory.rmdir()
        directory.touch()
    notice = "agent-pfc: cannot write activity logs in "
    for _ in range(2):
        _emit(handler, "lost")
        _emit(handler, "seen", level=logging.ERROR)
        _emit(handler, "seen again", level=logging.ERROR)
        lines = capsys.readouterr().err.split("\n")[:-1]
        assert lines[0].startswith(notice)
        assert lines[1:] == ["seen", "seen again"]
        directory.unlink()
        _emit(handler, "recovered")
        assert capsys.readouterr().err == ""
        assert _files(directory) == {_name(): "recovered\n"}
        (directory / _name()).unlink()
        directory.rmdir()
        directory.touch()


class _Refusing(io.StringIO):
    def write(self, text: str) -> int:
        raise OSError(errno.EPIPE, "Broken pipe")


def _closed() -> io.StringIO:
    stream = io.StringIO()
    stream.close()
    return stream


@pytest.mark.parametrize("stream", [None, _Refusing(), _closed()])
def test_a_missing_or_failing_standard_error_stops_nothing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    stream: io.StringIO | None,
) -> None:
    directory = tmp_path / "logs"
    directory.touch()
    with monkeypatch.context() as patch:
        patch.setattr("sys.stderr", stream)
        handler = _handler(directory)
        _emit(handler, "lost", level=logging.ERROR)
        directory.unlink()
        _emit(handler, "next")
    assert _files(directory) == {_name(): "next\n"}
    assert capsys.readouterr() == ("", "")


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.lstat().st_mode)


@pytest.fixture
def open_mask() -> Iterator[None]:
    """Nothing is taken away from the permissions a new file or folder asks for."""
    previous = os.umask(0)
    yield
    os.umask(previous)


posix_only = pytest.mark.skipif(
    not hasattr(os, "geteuid"), reason="no such permissions"
)


class _ToLog(io.TextIOBase):
    """Standard error that is sent back into logging, as some services do."""

    def __init__(self, logger: logging.Logger) -> None:
        self.logger = logger
        self.written: list[str] = []

    def write(self, text: str) -> int:
        self.written.append(text)
        # Fails the test where a process would go round for ever.
        assert len(self.written) <= 20, "standard error is feeding itself"
        self.logger.warning("%s", text)
        return len(text)


def _logger(
    handler: logging.Handler, monkeypatch: pytest.MonkeyPatch
) -> logging.Logger:
    logger = logging.Logger("redirected")  # noqa: LOG001 - left unregistered
    monkeypatch.setattr(logger, "handlers", [handler])
    return logger


def test_standard_error_sent_back_into_logging_does_not_feed_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "logs"
    directory.touch()
    with monkeypatch.context() as patch:
        handler = _handler(directory, max_bytes=10**9)
        logger = _logger(handler, monkeypatch)
        stream = _ToLog(logger)
        patch.setattr("sys.stderr", stream)
        logger.warning("first")
        logger.warning("second")
    # The notice comes first, from the handler's start, before the redirection.
    assert stream.written == ["first\n", "second\n"]
    directory.unlink()
    logger.warning("recovered")
    assert _files(directory) == {_name(): "recovered\n"}


def test_a_failure_that_starts_after_the_redirection_does_not_feed_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "logs"
    handler = _handler(directory, max_bytes=10**9)
    logger = _logger(handler, monkeypatch)
    stream = _ToLog(logger)
    with monkeypatch.context() as patch:
        patch.setattr("sys.stderr", stream)
        directory.rmdir()
        directory.touch()
        logger.warning("lost")
    notice, line = stream.written
    assert notice.startswith("agent-pfc: cannot write activity logs in ")
    assert line == "lost\n"


def test_one_thread_writing_to_standard_error_does_not_silence_another(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "file").touch()
    first = _handler(tmp_path / "file")
    second = _handler(tmp_path / "file")
    written: list[str] = []

    class Waiting(io.TextIOBase):
        def write(self, text: str) -> int:
            written.append(text)
            if text == "first\n":
                other = threading.Thread(
                    target=_emit, args=(second, "second"), kwargs={"level": 40}
                )
                other.start()
                other.join(10)
            return len(text)

    with monkeypatch.context() as patch:
        patch.setattr("sys.stderr", Waiting())
        _emit(first, "first", level=logging.ERROR)
    assert written == ["first\n", "second\n"]


@posix_only
@pytest.mark.usefixtures("open_mask")
def test_every_folder_made_for_the_logs_is_private_to_its_owner(tmp_path: Path) -> None:
    tmp_path.chmod(0o755)
    directory = tmp_path / "one" / "two" / "logs"
    _emit(_handler(directory), "one")
    made = [tmp_path / "one", tmp_path / "one" / "two", directory]
    assert [_mode(folder) for folder in made] == [0o700] * 3
    assert _mode(tmp_path) == 0o755
    assert _files(directory) == {_name(): "one\n"}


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


@posix_only
@pytest.mark.usefixtures("open_mask")
def test_new_folders_and_files_are_private_to_their_owner(tmp_path: Path) -> None:
    directory = tmp_path / "logs"
    _emit(_handler(directory), "one")
    assert _mode(directory) == 0o700
    assert _mode(directory / _name()) == 0o600


@posix_only
def test_agent_pfcs_own_folders_are_made_private(tmp_path: Path) -> None:
    above = tmp_path / ".agent-pfc"
    directory = above / "logs"
    directory.mkdir(parents=True)
    above.chmod(0o777)
    directory.chmod(0o755)
    _emit(_handler(directory, above=above), "one")
    assert (_mode(above), _mode(directory)) == (0o700, 0o700)


@posix_only
def test_another_existing_folder_keeps_its_permissions(tmp_path: Path) -> None:
    tmp_path.chmod(0o750)
    _emit(_handler(tmp_path), "one")
    assert _mode(tmp_path) == 0o750
    assert _files(tmp_path) == {_name(): "one\n"}


@pytest.mark.parametrize("kind", ["symbolic", "dangling", "hard"])
def test_a_symlink_at_todays_file_name_moves_to_the_next_number(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    target = tmp_path / "target"
    if kind != "dangling":
        target.write_text("kept")
    directory = tmp_path / "logs"
    directory.mkdir()
    if kind == "hard":
        (directory / _name()).hardlink_to(target)
    else:
        (directory / _name()).symlink_to(target)
    handler = _handler(directory)
    _emit(handler, "one")
    _emit(handler, "two")
    assert capsys.readouterr() == ("", "")
    assert (directory / _name(number="-1")).read_text() == "one\ntwo\n"
    if kind == "dangling":
        assert not target.exists()
    else:
        assert target.read_text() == "kept"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no named pipes")
def test_a_pipe_in_place_of_a_file_does_not_stall_the_process(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    os.mkfifo(tmp_path / _name())
    _emit(_handler(tmp_path), "one")
    assert capsys.readouterr() == ("", "")
    assert (tmp_path / _name(number="-1")).read_text() == "one\n"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no named pipes")
def test_nothing_is_written_into_a_pipe_that_has_a_reader(tmp_path: Path) -> None:
    os.mkfifo(tmp_path / _name())
    reader = os.open(tmp_path / _name(), os.O_RDONLY | os.O_NONBLOCK)
    try:
        _emit(_handler(tmp_path), "one")
        # No writer is left and nothing was written, so this reads the end.
        assert os.read(reader, 100) == b""
    finally:
        os.close(reader)
    assert (tmp_path / _name(number="-1")).read_text() == "one\n"


@posix_only
def test_a_file_of_another_user_is_reported_once_and_left_untouched(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A test cannot give a file away, so the opened file's owner is simulated.
    fstat = os.fstat

    def foreign(descriptor: int) -> os.stat_result:
        values = list(fstat(descriptor))
        values[stat.ST_UID] += 1
        return os.stat_result(values)

    (tmp_path / _name()).write_text("kept\n")
    handler = _handler(tmp_path)
    with monkeypatch.context() as patch:
        patch.setattr(os, "fstat", foreign)
        _emit(handler, "one")
        _emit(handler, "two")
    _assert_reported_once(capsys, tmp_path, "belongs to another user")
    assert _files(tmp_path) == {_name(): "kept\n"}


def _fill_the_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    """Writes take a few bytes, then fail."""
    write = os.write

    def full(descriptor: int, data: bytes) -> int:
        monkeypatch.setattr(os, "write", refuse)
        return write(descriptor, data[:3])

    def refuse(descriptor: int, data: bytes) -> int:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "write", full)


def test_a_write_that_fails_part_way_leaves_no_partial_line(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = _handler(tmp_path)
    _emit(handler, "before")
    with monkeypatch.context() as patch:
        _fill_the_disk(patch)
        _emit(handler, "lost record")
    _emit(handler, "after")
    assert _files(tmp_path) == {_name(): "before\nafter\n"}
    _assert_reported_once(capsys, tmp_path, "No space left")


def test_a_partial_line_that_cannot_be_removed_is_left_behind_in_its_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(descriptor: int, size: int) -> None:
        raise OSError(errno.EIO, "I/O error")

    handler = _handler(tmp_path)
    with monkeypatch.context() as patch:
        _fill_the_disk(patch)
        patch.setattr(os, "ftruncate", refuse)
        _emit(handler, "lost record")
    _emit(handler, "after")
    assert _files(tmp_path) == {_name(): "los", _name(number="-1"): "after\n"}


def test_a_line_written_in_pieces_is_written_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write = os.write
    monkeypatch.setattr(os, "write", lambda fd, data: write(fd, data[:2]))
    _emit(_handler(tmp_path), "a longer line")
    assert _files(tmp_path) == {_name(): "a longer line\n"}


def test_a_junction_is_treated_as_a_link(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Only Windows has junctions, so one is simulated.
    monkeypatch.setattr(Path, "is_junction", lambda path: path == tmp_path)
    _emit(_handler(tmp_path), "one")
    _assert_reported_once(capsys, tmp_path, "is a link")
    assert list(tmp_path.iterdir()) == []


def test_an_older_record_does_not_move_the_day_back(tmp_path: Path) -> None:
    handler = _handler(tmp_path)
    tomorrow = TODAY + timedelta(days=1)
    _emit(handler, "one", tomorrow)
    _emit(handler, "late", TODAY)
    assert _files(tmp_path) == {_name(tomorrow): "one\nlate\n"}


def test_keep_days_1_keeps_only_today(tmp_path: Path) -> None:
    (tmp_path / _old(0)).touch()
    (tmp_path / _old(1)).touch()
    _handler(tmp_path, keep_days=1)
    assert sorted(_files(tmp_path)) == [_old(0)]
