"""The store of local model files, against a fake fetcher."""

import hashlib
import sys
from contextlib import AbstractContextManager
from dataclasses import replace
from pathlib import Path, PurePath

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry
from agent_pfc.core.common.settings import ModelChoice, ModelMode
from agent_pfc.core.models import store as store_module
from agent_pfc.core.models.manifest import ModelManifest
from agent_pfc.core.models.store import LocalModelStore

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
    """Records each request; writes `content`, or raises `failure`."""

    def __init__(self) -> None:
        self.requests: list[ManifestEntry] = []
        self.content = CONTENT
        self.failure: Exception | None = None

    def fetch(self, entry: ManifestEntry, destination: PurePath) -> None:
        self.requests.append(entry)
        Path(destination).write_bytes(self.content)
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
    assert store.ensure(CHOICE) == path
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


def test_a_file_changed_between_two_calls_is_caught(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    path = present(tmp_path)
    assert store.ensure(CHOICE) == path
    path.write_bytes(b"changed")
    assert Path(store.ensure(CHOICE)).read_bytes() == CONTENT
    assert fetcher.requests == [PIN]


def part_path(model_dir: Path) -> Path:
    return final_path(model_dir).with_name("m.gguf.part")


def test_an_absent_model_is_downloaded_verified_and_kept(
    store: LocalModelStore, fetcher: FakeFetcher, tmp_path: Path
) -> None:
    assert store.ensure(CHOICE) == final_path(tmp_path)
    assert final_path(tmp_path).read_bytes() == CONTENT
    assert not part_path(tmp_path).exists()
    assert fetcher.requests == [PIN]


def test_a_damaged_file_is_replaced_by_a_verified_download(
    store: LocalModelStore, tmp_path: Path
) -> None:
    path = present(tmp_path, b"damaged")
    assert store.ensure(CHOICE) == path
    assert path.read_bytes() == CONTENT


REFUSED = Failure(FailureKind.BACKEND_FAILED, "access was refused")


@pytest.mark.parametrize(
    ("content", "failure"),
    [(b"wrong", None), (CONTENT[:3], REFUSED), (CONTENT, OSError("/secret/path"))],
    ids=["checksum", "fetch", "write"],
)
@pytest.mark.parametrize("before", [None, b"damaged"], ids=["absent", "damaged"])
def test_a_failed_download_changes_nothing_under_the_final_name(
    content: bytes,
    failure: Exception | None,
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
    assert not part_path(tmp_path).exists()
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


def test_a_stale_part_file_is_discarded(
    store: LocalModelStore, tmp_path: Path
) -> None:
    final_path(tmp_path).parent.mkdir(parents=True)
    part_path(tmp_path).write_bytes(b"left over")
    assert store.ensure(CHOICE).name == "m.gguf"
    assert not part_path(tmp_path).exists()


def test_a_second_ensure_during_a_download_fails_and_leaves_it_alone(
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
    second = LocalModelStore(tmp_path, ModelManifest((PIN,)), second_fetcher)
    assert first.ensure(CHOICE) == final_path(tmp_path)
    assert seen == ["model huggingface/owner/model has a download in progress"]
    assert second_fetcher.requests == []


def test_a_file_finished_by_another_process_before_the_lock_is_not_fetched_again(
    store: LocalModelStore,
    fetcher: FakeFetcher,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    present(tmp_path, b"damaged")
    real = store_module.try_lock

    def finished_meanwhile(path: Path) -> AbstractContextManager[bool]:
        final_path(tmp_path).write_bytes(CONTENT)
        return real(path)

    monkeypatch.setattr(store_module, "try_lock", finished_meanwhile)
    assert store.ensure(CHOICE) == final_path(tmp_path)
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
