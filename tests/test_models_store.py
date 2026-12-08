"""The store of local model files, against a fake fetcher."""

import hashlib
from dataclasses import replace
from pathlib import Path, PurePath

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.models import ManifestEntry
from agent_pfc.core.common.settings import ModelChoice, ModelMode
from agent_pfc.core.models.manifest import ModelManifest
from agent_pfc.core.models.store import LocalModelStore

CONTENT = b"the bytes of the model"
PIN = ManifestEntry(
    provider="huggingface",
    model="owner/model",
    file="m.gguf",
    revision="abc123",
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
    store: LocalModelStore, tmp_path: Path
) -> None:
    path = present(tmp_path)
    assert store.ensure(CHOICE) == path
    path.write_bytes(b"changed")
    assert failure_of(store).kind is FailureKind.BACKEND_FAILED
