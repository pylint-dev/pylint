"""Regression test for https://github.com/pylint-dev/pylint/issues/9908

With postponed evaluation of annotations, a type alias defined as a string
is not indexed at runtime when it is used inside an annotation.
"""

# pylint: disable=missing-function-docstring,missing-class-docstring,too-few-public-methods
from __future__ import annotations

from typing import TypeAlias, TypeVar

T = TypeVar("T")

StrAlias: TypeAlias = "list[T]"

annotated_variable: StrAlias[int]


def function_argument(value: StrAlias[int]) -> None:
    print(value)


def function_return() -> StrAlias[int]:
    return []


class ClassAttribute:
    attribute: StrAlias[int]


# Outside of an annotation, the string is indexed at runtime.
NOT_AN_ANNOTATION = StrAlias[int]  # [invalid-sequence-index]
