"""Live check of the two default models through the factories. Not run by pytest.

    python tests/live/check_models.py HOME_FOLDER [embed|infer|all]

HOME_FOLDER holds the models folder, `.agent-pfc/models`, which the module 2
store fills when a file is missing. Behind a TLS-intercepting proxy set
SSL_CERT_FILE first. It needs the real files, takes minutes and several GB, and
prints what it finds; it exits non-zero when a check fails.

The models run on the GPU where llama.cpp can use one. To run it on the CPU,
write HOME_FOLDER/.agent-pfc/config.toml with

    [models.embedding]
    gpu_layers = 0

    [models.inference]
    gpu_layers = 0

Peak memory is not measured where Python has no resource module, as on Windows.
"""

import sys
import time
from pathlib import Path

import numpy as np

from agent_pfc.core.common.failures import Failure
from agent_pfc.core.config.loader import load_settings
from agent_pfc.core.locations.layout import locate
from agent_pfc.core.models.httpx_fetcher import HttpxFetcher
from agent_pfc.core.models.packaged import load_packaged_manifest
from agent_pfc.core.models.store import LocalModelStore
from agent_pfc.core.runtime.factory import build_embedder, build_inference_model
from agent_pfc.core.runtime.llama_inference import max_input_tokens

DOCS = [
    "Test files are named test_<module>.py and live in the tests folder.",
    "The memory server listens on port 7737 on the local machine.",
    "Always run mypy before committing a change.",
    "Dogs are usually friendly with children.",
]
QUESTIONS = [
    "How should I name a new test file?",
    "Which port does the server use?",
    "What must I check before I commit?",
]
FILLER = "Dogs are usually friendly with children and enjoy long walks. "
SHAPE = {
    "type": "object",
    "properties": {"summary": {"type": "string"}},
    "required": ["summary"],
}
RULE = "The team agreed on rule number {}: files are named test_<module>.py. "

failed: list[str] = []


def check(ok: bool, what: str) -> None:
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failed.append(what)


def peak_memory() -> str:
    """The process's peak memory so far, or that it was not measured."""
    if sys.platform == "win32":
        return "not measured"
    try:
        import resource
    except ImportError:
        return "not measured"
    # ru_maxrss is bytes on macOS and kilobytes on Linux.
    scale = 1e6 if sys.platform == "darwin" else 1e3
    return f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / scale:.0f} MB"


def main(home: Path, which: str) -> None:
    locations = locate(home, home / "temp")
    settings = load_settings(locations)
    manifest = load_packaged_manifest()
    store = LocalModelStore(locations.model_dir, manifest, HttpxFetcher(timeout=300.0))
    print(f"context sizes: {settings.embedding_context_tokens} embedding, "
          f"{settings.inference_context_tokens} inference")
    print(f"gpu_layers: {settings.embedding_compute.gpu_layers} embedding, "
          f"{settings.inference_compute.gpu_layers} inference")
    if which in ("embed", "all"):
        embed(settings, store, manifest)
    if which in ("infer", "all"):
        infer(settings, store)


def embed(settings, store, manifest) -> None:  # type: ignore[no-untyped-def]
    started = time.time()
    embedder = build_embedder(settings, store)
    print(f"build_embedder {time.time() - started:.1f}s")
    pin = manifest.pin_for(settings.embedding_model)
    fingerprint = embedder.fingerprint
    check(fingerprint.model_digest == pin.sha256, "model_digest equals the manifest")
    started = time.time()
    docs = embedder.encode(DOCS)
    print(f"encode {len(DOCS)} texts {time.time() - started:.2f}s")
    check(docs.shape == (len(DOCS), fingerprint.dimension), "one row each, one size")
    check(bool(np.allclose(np.linalg.norm(docs, axis=1), 1.0, atol=1e-4)), "unit rows")
    queries = embedder.encode_query(QUESTIONS)
    plain = embedder.encode(QUESTIONS)
    check(not np.allclose(queries, plain), "the prefix changes the query vector")
    print(f"text_convention: {fingerprint.text_convention}")
    for label, vectors in (("with the prefix", queries), ("without it", plain)):
        print(f"similarity {label}, a row per question and a column per text:")
        for row in vectors @ docs.T:
            print("  " + " ".join(f"{value:.3f}" for value in row))
    check((queries @ docs.T).argmax(axis=1).tolist() == [0, 1, 2], "related is nearest")
    # No text is cut short: more text at the end must change the vector, up to the
    # limit; past the limit the text is refused.
    limit = settings.embedding_context_tokens
    sizes = [limit // 8, limit // 2, limit * 3 // 4, limit - 100]
    for size in sizes:
        text = FILLER * (size // 12)
        a = embedder.encode([text])[0]
        b = embedder.encode([text + "Invoices and tax filing deadlines."])[0]
        check(float(a @ b) < 0.9999, f"text of about {size} tokens is read to the end")
    try:
        embedder.encode([FILLER * (limit // 8)])
        check(False, "a text over the limit is refused")
    except Failure as failure:
        check(failure.kind.value == "invalid_input", "a text over the limit is refused")
    print(f"embedder peak memory {peak_memory()}")


def infer(settings, store) -> None:  # type: ignore[no-untyped-def]
    started = time.time()
    model = build_inference_model(settings, store)
    limit = max_input_tokens(settings.inference_context_tokens)
    print(f"build_inference_model {time.time() - started:.1f}s, "
          f"max_input_tokens {limit}, peak {peak_memory()}")
    shape = {
        "type": "object",
        "properties": {"count": {"type": "integer"}},
        "required": ["count"],
    }
    started = time.time()
    answer = model.complete("Count the apples.", "Three apples and two pears.", shape)
    print(f"answer {time.time() - started:.1f}s: {dict(answer)}")
    check(isinstance(answer.get("count"), int), "a JSON object under the answer_shape")
    # Near the limit: what the parser's largest window costs.
    text, number = "", 0
    while len(text) < 3 * (limit - 300):
        text += RULE.format(number)
        number += 1
    started = time.time()
    answer = model.complete("Say in one sentence what the text decides.", text, SHAPE)
    print(f"near the limit ({len(text)} characters) {time.time() - started:.1f}s")
    check(isinstance(answer.get("summary"), str), "an answer near the limit")
    try:
        model.complete("Say what it decides.", text * 3, SHAPE)
        check(False, "input over the limit is refused")
    except Failure as failure:
        check(failure.kind.value == "invalid_input", "input over the limit is refused")
    print(f"inference peak memory {peak_memory()}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) == 3 else "all")
    print("FAILED: " + "; ".join(failed) if failed else "all checks passed")
    raise SystemExit(1 if failed else 0)
