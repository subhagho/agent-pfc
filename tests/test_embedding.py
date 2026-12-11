from dataclasses import fields, replace
from typing import Any

import numpy as np
import pytest
from fake_embedder import FakeEmbedder, fake_fingerprint

from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.vector_checks import require_texts, vector_fault

SECRET = "s3cret-value"


def _fingerprint(**change: Any) -> EncoderFingerprint:
    return replace(fake_fingerprint(), **change)


def _refused(**change: Any) -> Failure:
    with pytest.raises(Failure) as caught:
        _fingerprint(**change)
    return caught.value


def test_identity_is_valid_with_and_without_digest_and_quantization() -> None:
    minimal = EncoderFingerprint(
        model_name="p/m",
        backend_name="b",
        backend_version="1",
        dimension=1,
        text_convention="raw",
        dtype="float16",
    )
    assert minimal.model_digest is None and minimal.quantization is None
    assert _fingerprint(model_digest=None, quantization=None) != fake_fingerprint()
    assert _fingerprint(model_digest="d") == _fingerprint(model_digest="d")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("model_name", " "),
        ("backend_name", ""),
        ("backend_version", "\t"),
        ("text_convention", " "),
        ("model_digest", " "),
        ("quantization", ""),
        ("model_name", "model-only"),
        ("model_name", "/model"),
        ("model_name", "provider/"),
        ("model_name", "provider/ "),
        ("dimension", 0),
        ("dimension", -3),
        ("dimension", True),
        ("dtype", "int8"),
        ("dtype", ">f4"),
        ("dtype", 32),
        ("dtype", "not-a-type"),
        ("dtype", " "),
    ],
)
def test_identity_refuses_invalid_fields_without_the_value(
    field: str, value: Any
) -> None:
    failure = _refused(**{field: value})
    assert failure.kind is FailureKind.INVALID_INPUT
    assert field in failure.message


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("model_name", f"{SECRET}/"),
        ("model_name", f"{SECRET}\0/m"),
        ("model_digest", f"{SECRET}\0"),
        ("dtype", SECRET),
    ],
)
def test_identity_failure_never_repeats_the_value(field: str, value: str) -> None:
    failure = _refused(**{field: value})
    assert field in failure.message and SECRET not in failure.message


def test_one_type_has_one_spelling() -> None:
    assert _fingerprint(dtype="f4") == fake_fingerprint()
    assert _fingerprint(dtype="<f4").dtype == "float32"
    assert _fingerprint(dtype="f2") == _fingerprint(dtype="float16")


def test_identities_differing_in_any_field_are_unequal() -> None:
    base = fake_fingerprint()
    assert base == fake_fingerprint()
    for field in fields(base):
        value = getattr(base, field.name)
        if field.name == "dtype":
            other: Any = "float64"
        elif field.name == "model_name":
            other = "fake/other"
        elif isinstance(value, int):
            other = value + 1
        else:
            other = f"{value}x"
        assert replace(base, **{field.name: other}) != base, field.name
    assert replace(base, model_digest=None) != base
    assert replace(base, quantization=None) != base


@pytest.mark.parametrize("texts", [["a", ""], ["a", "  "], ["\n"]])
def test_blank_texts_are_refused_naming_the_position_only(texts: list[str]) -> None:
    with pytest.raises(Failure) as caught:
        require_texts(texts)
    assert caught.value.kind is FailureKind.INVALID_INPUT
    assert caught.value.message == f"text {len(texts) - 1} is empty or whitespace only"


@pytest.mark.parametrize("item", [None, 5, b"x"])
def test_an_item_that_is_not_text_is_refused_naming_its_position_only(
    item: Any,
) -> None:
    with pytest.raises(Failure) as caught:
        require_texts(["ok", item])
    assert caught.value.kind is FailureKind.INVALID_INPUT
    assert caught.value.message == "text 1 must be text"


def test_blank_text_is_refused_before_the_backend_computes_anything() -> None:
    inner = FakeEmbedder()
    for method in (inner.encode, inner.encode_query):
        with pytest.raises(Failure, match="text 1"):
            method(["fine", " "])
    require_texts([])  # no texts is valid


@pytest.mark.parametrize("texts", ["abc", "", b"abc"])
def test_require_texts_refuses_a_bare_str_and_bytes(texts: Any) -> None:
    with pytest.raises(Failure) as raised:
        require_texts(texts)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert "abc" not in str(raised.value)


def test_vector_fault_reports_each_kind_of_invalid_vector() -> None:
    fingerprint = fake_fingerprint()
    good = FakeEmbedder().encode(["a"])[0]
    assert vector_fault(good, fingerprint) is None
    assert "shape" in str(vector_fault(good[:4], fingerprint))
    assert "dtype" in str(vector_fault(good.astype(np.float64), fingerprint))
    nan = good.copy()
    nan[0] = np.nan
    assert "non-finite" in str(vector_fault(nan, fingerprint))
    assert "norm" in str(vector_fault(good * 2, fingerprint))
    assert "norm" in str(vector_fault(np.zeros(8, np.float32), fingerprint))


def test_fake_query_vectors_differ_from_stored_text_vectors() -> None:
    fake = FakeEmbedder()
    stored, query = fake.encode(["a"]), fake.encode_query(["a"])
    assert not np.array_equal(stored, query)
    assert vector_fault(query[0], fake.fingerprint) is None
