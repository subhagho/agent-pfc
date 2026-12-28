"""The checks that hold a fake or a backend class to a protocol."""

from typing import Protocol

import pytest
from protocol_checks import assert_implements, assert_matches


class Base(Protocol):
    def first(self, value: int) -> str: ...


class Derived(Base, Protocol):
    def second(self) -> None: ...

    @property
    def third(self) -> int: ...


class Exact:
    def first(self, value: int) -> str:
        return ""

    def second(self) -> None:
        pass

    @property
    def third(self) -> int:
        return 0


def test_assert_matches_and_assert_implements_follow_bases() -> None:
    # A member of the base counts: a class without it is refused by both checks.
    class WithoutFirst:
        def second(self) -> None:
            pass

        @property
        def third(self) -> int:
            return 0

    assert_matches(Exact, Derived)
    assert_implements(Exact, Derived)
    with pytest.raises(AssertionError):
        assert_matches(WithoutFirst, Derived)
    with pytest.raises(AssertionError, match="first"):
        assert_implements(WithoutFirst, Derived)

    # The signature of a base member is held too.
    class ChangedFirst(Exact):
        def first(self, other: int) -> str:
            return ""

    with pytest.raises(AssertionError, match="Derived.first"):
        assert_matches(ChangedFirst, Derived)
    with pytest.raises(AssertionError, match="Derived.first"):
        assert_implements(ChangedFirst, Derived)


def test_assert_implements_allows_extra_members_and_refuses_a_missing_one() -> None:
    class WithExtras(Exact):
        def close(self) -> None:
            pass

        def _helper(self) -> None:
            pass

    assert_implements(WithExtras, Derived)
    # assert_matches wants exactly the protocol's members.
    with pytest.raises(AssertionError):
        assert_matches(WithExtras, Derived)

    class Missing:
        def first(self, value: int) -> str:
            return ""

        @property
        def third(self) -> int:
            return 0

    with pytest.raises(AssertionError, match="second"):
        assert_implements(Missing, Derived)

    class Different:
        def first(self, value: int) -> str:
            return ""

        def second(self, extra: int) -> None:
            pass

        @property
        def third(self) -> int:
            return 0

    with pytest.raises(AssertionError, match="Derived.second"):
        assert_implements(Different, Derived)

    class NotAProperty(Exact):
        third = 0

    with pytest.raises(AssertionError, match="Derived.third"):
        assert_implements(NotAProperty, Derived)
