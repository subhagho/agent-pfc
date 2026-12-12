"""The store of local model files, against a fake fetcher."""

import hashlib
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import replace
from pathlib import Path, PurePath

import pytest

import agent_pfc
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry
from agent_pfc.core.common.settings import ModelChoice, ModelMode
from agent_pfc.core.models import lock as lock_module
from agent_pfc.core.models import store as store_module
from agent_pfc.core.models.manifest import ModelManifest
from agent_pfc.core.models.store import LocalModelStore
from agent_pfc.core.utils.files import file_identity

CONTENT = b"the bytes of the model"
PIN = ManifestEntry(
    provider="huggingface",
    model="owner/model",
    file="m.gguf",
    revision="370f27d7550e0def9b39c1f16d3fbaa13aa67728",
    sha256=hashlib.sha256(CONTENT).hexdigest(),
)
CHOICE = ModelChoice(
    mode=ModelMode.LOCAL, provider="huggingface", model="owner/model", file="m.gguf"
)


class FakeFetcher:
    """Records each request and the bytes it found at the destination; continues
    them with the rest of `content`, then raises `failure` if there is one."""

    def __init__(self) -> None:
        self.requests: list[ManifestEntry] = []
        self.found: list[bytes] = []
        self.content = CONTENT
        self.failure: Exception | None = None

    def fetch(self, entry: ManifestEntry, destination: PurePath) -> None:
        self.requests.append(entry)
        path = Path(destination)
        found = path.read_bytes() if path.exists() else b""
        self.found.append(found)
        path.write_bytes(found + self.content[len(found) :])
        if self.failure is not None:
            raise self.failure


@pytest.fixture
def fetcher() -> FakeFetcher:
    return FakeFetcher()


@pytest.fixture
def store(tmp_path: Path, fetcher: FakeFetcher) -> LocalModelStore:
    return LocalModelStore(tmp_path, ModelManifest((PIN,)), fetcher)


def final_path(model_dir: Path) -> Path:
    return model_dir / "huggingface" / "owner" / "model" / "m.gguf"


def present(model_dir: Path, content: bytes = CONTENT) -> Path:
    path = final_path(model_dir)
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    return path


def failure_of(store: LocalModelStore, choice: ModelChoice = CHOICE) -> Failure:
    with pytest.raises(Failure) as raised:
        store.ensure(choice)
    return raised.value


@pytest.mark.parametrize(
    "choice",
    [
        replace(CHOICE, model="owner/other"),
        ModelChoice(mode=ModelMode.EXTERNAL, provider="huggingface", model="owner/m"),
    ],
)
def test_an_external_or_unlisted_choice_is_refused_before_any_request(
    choice: ModelChoice,
    store: LocalModelStore,
    fetcher: FakeFetcher,
    tmp_path: Path,
) -> None:
    assert failure_of(store, choice).kind is FailureKind.INVALID_CONFIGURATION
    assert fetcher.requests == []
    assert list(tmp_path.iterdir()) == []


def test_a_present_file_with_the_right_checksum_is_returned_with_no_fetch(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    path = present(tmp_path)
    assert store.ensure(CHOICE).path == path
    assert fetcher.requests == []


def test_the_present_file_is_hashed_on_every_call(
    store: LocalModelStore,
    fetcher: FakeFetcher,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    present(tmp_path)
    hashed: list[str] = []
    real = hashlib.file_digest

    def counting(stream: object, name: str) -> object:
        hashed.append(name)
        return real(stream, name)  # type: ignore[arg-type, call-overload]

    monkeypatch.setattr(hashlib, "file_digest", counting)
    store.ensure(CHOICE)
    store.ensure(CHOICE)
    assert hashed == ["sha256", "sha256"]


@pytest.mark.parametrize("found", ["present", "absent", "whole part"])
def test_ensure_returns_the_verified_file_and_hashes_it_once(
    found: str,
    store: LocalModelStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if found == "present":
        present(tmp_path)
    elif found == "whole part":
        left_over(tmp_path, CONTENT)
    hashed: list[str] = []
    real = hashlib.file_digest

    def counting(stream: object, name: str) -> object:
        hashed.append(name)
        return real(stream, name)  # type: ignore[arg-type, call-overload]

    monkeypatch.setattr(hashlib, "file_digest", counting)
    verified = store.ensure(CHOICE)
    assert verified.path == final_path(tmp_path)
    assert verified.sha256 == PIN.sha256
    # Under its final name, which is what a loader looks at.
    assert verified.identity == file_identity(final_path(tmp_path))
    assert hashed == ["sha256"]


def rewritten(path: Path) -> None:
    path.write_bytes(CONTENT + b"!")


def replaced(path: Path) -> None:
    """By another file of the same size and modification time."""
    before = path.stat()
    other = path.with_name("other")
    other.write_bytes(CONTENT[::-1])
    os.utime(other, ns=(before.st_atime_ns, before.st_mtime_ns))
    os.replace(other, path)


def touched(path: Path) -> None:
    before = path.stat()
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))


def grown(path: Path) -> None:
    """In place and with its modification time put back: only the size differs."""
    before = path.stat()
    with path.open("ab") as stream:
        stream.write(b"!")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))


@pytest.mark.parametrize("change", [rewritten, replaced, touched, grown])
def test_a_change_after_ensure_gives_a_different_identity(
    change: Callable[[Path], None], store: LocalModelStore, tmp_path: Path
) -> None:
    present(tmp_path)
    verified = store.ensure(CHOICE)
    assert file_identity(verified.path) == verified.identity
    change(final_path(tmp_path))
    assert file_identity(verified.path) != verified.identity


def test_a_change_made_while_the_file_is_hashed_gives_a_different_identity(
    store: LocalModelStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    present(tmp_path)
    real = hashlib.file_digest

    def changed_under_it(stream: object, name: str) -> object:
        digest = real(stream, name)  # type: ignore[arg-type, call-overload]
        touched(final_path(tmp_path))
        return digest

    monkeypatch.setattr(hashlib, "file_digest", changed_under_it)
    verified = store.ensure(CHOICE)
    assert file_identity(verified.path) != verified.identity


def test_a_file_whose_identity_cannot_be_read_is_a_backend_failure(
    store: LocalModelStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    present(tmp_path)

    def refused(path: PurePath) -> None:
        raise PermissionError(f"no access to {path}")

    monkeypatch.setattr(store_module, "file_identity", refused)
    raised = failure_of(store)
    assert raised.kind is FailureKind.BACKEND_FAILED
    assert raised.message == "model huggingface/owner/model cannot be read"


def test_a_file_changed_between_two_calls_is_caught(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    path = present(tmp_path)
    assert store.ensure(CHOICE).path == path
    path.write_bytes(b"changed")
    assert Path(store.ensure(CHOICE).path).read_bytes() == CONTENT
    assert fetcher.requests == [PIN]


def part_path(model_dir: Path) -> Path:
    return final_path(model_dir).with_name(f"m.gguf.{PIN.sha256[:16]}.part")


def test_an_absent_model_is_downloaded_verified_and_kept(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert final_path(tmp_path).read_bytes() == CONTENT
    assert not part_path(tmp_path).exists()
    assert fetcher.requests == [PIN]


def test_a_damaged_file_is_replaced_by_a_verified_download(
    store: LocalModelStore, tmp_path: Path
) -> None:
    path = present(tmp_path, b"damaged")
    assert store.ensure(CHOICE).path == path
    assert path.read_bytes() == CONTENT


REFUSED = Failure(FailureKind.BACKEND_FAILED, "access was refused")


@pytest.mark.parametrize(
    ("content", "failure", "left"),
    [
        (b"wrong", None, None),
        (CONTENT[:3], REFUSED, CONTENT[:3]),
        (CONTENT, OSError("/secret/path"), CONTENT),
    ],
    ids=["checksum", "fetch", "write"],
)
@pytest.mark.parametrize("before", [None, b"damaged"], ids=["absent", "damaged"])
def test_a_failed_download_changes_nothing_under_the_final_name(
    content: bytes,
    failure: Exception | None,
    left: bytes | None,
    before: bytes | None,
    store: LocalModelStore,
    fetcher: FakeFetcher,
    tmp_path: Path,
) -> None:
    if before is not None:
        present(tmp_path, before)
    fetcher.content = content
    fetcher.failure = failure
    raised = failure_of(store)
    assert raised.kind is FailureKind.BACKEND_FAILED
    assert "secret" not in raised.message
    assert str(tmp_path) not in raised.message
    path = final_path(tmp_path)
    assert (path.read_bytes() if path.exists() else None) == before
    # An unfinished download is kept; a wrong one, fetched from zero, is not.
    part = part_path(tmp_path)
    assert (part.read_bytes() if part.exists() else None) == left
    # One request for the pinned file: no retry, other model or other revision.
    assert fetcher.requests == [PIN]


@pytest.mark.skipif(sys.platform == "win32", reason="chmod does not stop writes")
def test_an_unwritable_folder_is_a_backend_failure(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    tmp_path.chmod(0o500)
    try:
        raised = failure_of(store)
    finally:
        tmp_path.chmod(0o700)
    assert raised.kind is FailureKind.BACKEND_FAILED
    assert raised.message == "model huggingface/owner/model cannot be written"
    assert list(tmp_path.iterdir()) == []
    assert fetcher.requests == []


def left_over(model_dir: Path, content: bytes) -> Path:
    path = part_path(model_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


@pytest.mark.parametrize("before", [None, b"damaged"], ids=["absent", "damaged"])
def test_a_whole_part_takes_the_final_name_with_no_fetch(
    before: bytes | None,
    store: LocalModelStore,
    fetcher: FakeFetcher,
    tmp_path: Path,
) -> None:
    if before is not None:
        present(tmp_path, before)
    left_over(tmp_path, CONTENT)
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert final_path(tmp_path).read_bytes() == CONTENT
    assert not part_path(tmp_path).exists()
    assert fetcher.requests == []


def left_for_other_pins(model_dir: Path) -> list[Path]:
    """Parts of the model file that are not of this pin, the older name among them."""
    folder = final_path(model_dir).parent
    folder.mkdir(parents=True, exist_ok=True)
    paths = [folder / "m.gguf.part", folder / "m.gguf.0123456789abcdef.part"]
    for path in paths:
        path.write_bytes(CONTENT[:5])
    return paths


def test_a_part_of_another_pin_is_not_continued_and_is_removed(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    others = left_for_other_pins(tmp_path)
    unrelated = final_path(tmp_path).with_name("other.gguf.part")
    unrelated.write_bytes(b"of another file")
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert fetcher.found == [b""]
    assert [path for path in others if path.exists()] == []
    assert unrelated.read_bytes() == b"of another file"


def test_a_part_of_another_pin_is_left_while_another_holds_the_lock(
    tmp_path: Path,
) -> None:
    others = left_for_other_pins(tmp_path)
    waiting = LocalModelStore(
        tmp_path, ModelManifest((PIN,)), FakeFetcher(), lock_wait=0
    )
    with lock_module.try_lock(final_path(tmp_path).with_name("m.gguf.lock")):
        assert failure_of(waiting).kind is FailureKind.BACKEND_FAILED
    assert all(path.exists() for path in others)


def test_a_leftover_that_cannot_be_removed_does_not_stop_the_download(
    store: LocalModelStore, tmp_path: Path
) -> None:
    # A folder of that name: removing a file fails for it on every system.
    stuck = final_path(tmp_path).with_name("m.gguf.0123456789abcdef.part")
    stuck.mkdir(parents=True)
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert stuck.is_dir()


@pytest.mark.parametrize("wait", [-1.0, float("nan")])
def test_a_lock_wait_that_is_not_0_or_more_is_refused_when_the_store_is_made(
    wait: float, tmp_path: Path
) -> None:
    with pytest.raises(Failure) as raised:
        LocalModelStore(
            tmp_path, ModelManifest((PIN,)), FakeFetcher(), lock_wait=wait
        )
    assert raised.value.kind is FailureKind.INVALID_CONFIGURATION


def test_a_killed_download_is_continued_from_the_part_and_not_started_again(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    left_over(tmp_path, CONTENT[:5])
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert fetcher.found == [CONTENT[:5]]
    assert final_path(tmp_path).read_bytes() == CONTENT
    assert not part_path(tmp_path).exists()


def test_what_an_interrupted_call_wrote_is_continued_by_the_next(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    fetcher.content = CONTENT[:7]
    fetcher.failure = REFUSED
    failure_of(store)
    fetcher.content = CONTENT
    fetcher.failure = None
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert fetcher.found == [b"", CONTENT[:7]]


def test_a_continued_part_that_fails_the_check_is_fetched_once_from_the_start(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    left_over(tmp_path, b"XXXXX")
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert fetcher.found == [b"XXXXX", b""]
    assert final_path(tmp_path).read_bytes() == CONTENT


def test_a_file_that_fails_after_a_fetch_from_zero_is_not_fetched_a_third_time(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    left_over(tmp_path, b"XXXXX")
    fetcher.content = b"wrong"
    assert failure_of(store).message == (
        "model huggingface/owner/model was downloaded with the wrong checksum"
    )
    assert fetcher.found == [b"XXXXX", b""]
    assert not part_path(tmp_path).exists()
    assert not final_path(tmp_path).exists()


def test_an_empty_part_is_not_a_continued_one(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    left_over(tmp_path, b"")
    fetcher.content = b"wrong"
    failure_of(store)
    assert len(fetcher.requests) == 1


@pytest.mark.skipif(sys.platform == "win32", reason="needs a symbolic link")
def test_a_part_that_is_a_link_is_not_written_through(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.write_bytes(b"not a model")
    part_path(tmp_path).parent.mkdir(parents=True)
    part_path(tmp_path).symlink_to(elsewhere)
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert elsewhere.read_bytes() == b"not a model"
    assert not final_path(tmp_path).is_symlink()
    assert fetcher.found == [b""]


def test_a_second_ensure_gives_up_when_the_wait_runs_out_and_leaves_the_first(
    tmp_path: Path,
) -> None:
    seen: list[str] = []

    class Reentrant(FakeFetcher):
        def fetch(self, entry: ManifestEntry, destination: PurePath) -> None:
            super().fetch(entry, destination)
            seen.append(failure_of(second).message)
            assert Path(destination).read_bytes() == CONTENT

    first = LocalModelStore(tmp_path, ModelManifest((PIN,)), Reentrant())
    second_fetcher = FakeFetcher()
    second = LocalModelStore(
        tmp_path, ModelManifest((PIN,)), second_fetcher, lock_wait=0.05
    )
    assert first.ensure(CHOICE).path == final_path(tmp_path)
    assert seen == ["model huggingface/owner/model has a download in progress"]
    assert second_fetcher.requests == []


class Signalling:
    """The time module for the lock, telling when something starts to wait."""

    def __init__(self, on_wait: Callable[[], object]) -> None:
        self._on_wait = on_wait

    def monotonic(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        self._on_wait()
        time.sleep(seconds)


def test_a_second_ensure_waits_for_the_first_and_returns_its_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fetching, waiting = threading.Event(), threading.Event()
    monkeypatch.setattr(lock_module, "time", Signalling(waiting.set))

    class Held(FakeFetcher):
        def fetch(self, entry: ManifestEntry, destination: PurePath) -> None:
            fetching.set()
            # Finishes only once the second call is seen to wait for it.
            assert waiting.wait(30)
            super().fetch(entry, destination)

    first_fetcher, second_fetcher = Held(), FakeFetcher()
    first = LocalModelStore(tmp_path, ModelManifest((PIN,)), first_fetcher)
    second = LocalModelStore(tmp_path, ModelManifest((PIN,)), second_fetcher)
    returned: list[PurePath] = []
    thread = threading.Thread(target=lambda: returned.append(first.ensure(CHOICE).path))
    thread.start()
    assert fetching.wait(30)
    assert second.ensure(CHOICE).path == final_path(tmp_path)
    thread.join(30)
    assert returned == [final_path(tmp_path)]
    assert first_fetcher.requests == [PIN]
    assert second_fetcher.requests == []


# Downloads in a process of its own: says when it has the lock, and finishes when
# told to.
OTHER_PROCESS = """
import sys, time
from pathlib import Path

from agent_pfc.core.common.models import ManifestEntry
from agent_pfc.core.common.settings import ModelChoice, ModelMode
from agent_pfc.core.models.manifest import ModelManifest
from agent_pfc.core.models.store import LocalModelStore
from agent_pfc.core.utils.files import file_identity

model_dir, started, go = (Path(arg) for arg in sys.argv[1:4])
content, sha256, revision = sys.argv[4].encode(), sys.argv[5], sys.argv[6]
names = {"provider": "huggingface", "model": "owner/model", "file": "m.gguf"}


class Fetcher:
    def fetch(self, entry, destination):
        started.write_text("")
        deadline = time.monotonic() + 30
        while not go.exists():
            if time.monotonic() > deadline:
                raise SystemExit("never told to finish")
            time.sleep(0.01)
        Path(destination).write_bytes(content)


pin = ManifestEntry(revision=revision, sha256=sha256, **names)
store = LocalModelStore(model_dir, ModelManifest((pin,)), Fetcher())
store.ensure(ModelChoice(mode=ModelMode.LOCAL, **names))
"""


def test_two_processes_call_ensure_and_the_second_waits_and_gets_the_file(
    store: LocalModelStore,
    fetcher: FakeFetcher,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    started, go = tmp_path / "started", tmp_path / "go"
    source = str(Path(agent_pfc.__file__).parents[1])
    other = subprocess.Popen(
        [
            sys.executable,
            "-c",
            OTHER_PROCESS,
            str(tmp_path),
            str(started),
            str(go),
            CONTENT.decode(),
            PIN.sha256,
            PIN.revision,
        ],
        env={**os.environ, "PYTHONPATH": source},
    )
    try:
        deadline = time.monotonic() + 30
        while not started.exists():
            assert other.poll() is None and time.monotonic() < deadline
            time.sleep(0.01)
        # The other process is told to finish only once this one waits for it.
        monkeypatch.setattr(lock_module, "time", Signalling(go.touch))
        assert store.ensure(CHOICE).path == final_path(tmp_path)
        assert other.wait(30) == 0
    finally:
        other.kill()
        other.wait()
    assert final_path(tmp_path).read_bytes() == CONTENT
    assert fetcher.requests == []


def test_a_file_finished_by_another_process_before_the_lock_is_not_fetched_again(
    store: LocalModelStore,
    fetcher: FakeFetcher,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    present(tmp_path, b"damaged")
    real = store_module.try_lock

    def finished_meanwhile(
        path: Path, wait: float = 0.0
    ) -> AbstractContextManager[bool]:
        final_path(tmp_path).write_bytes(CONTENT)
        return real(path, wait)

    monkeypatch.setattr(store_module, "try_lock", finished_meanwhile)
    assert store.ensure(CHOICE).path == final_path(tmp_path)
    assert fetcher.requests == []


@pytest.mark.parametrize(
    "kind", [FailureKind.BACKEND_FAILED, FailureKind.INVALID_CONFIGURATION]
)
def test_a_fetch_failure_keeps_its_kind_and_reason_and_names_the_model(
    kind: FailureKind, store: LocalModelStore, fetcher: FakeFetcher
) -> None:
    fetcher.failure = Failure(kind, "access was refused")
    raised = failure_of(store)
    assert raised.kind is kind
    assert raised.message == (
        "model huggingface/owner/model could not be downloaded: access was refused"
    )
