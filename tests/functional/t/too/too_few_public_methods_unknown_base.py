"""Don't count public methods when a base class cannot be inferred.

Regression test for https://github.com/pylint-dev/pylint/issues/10602
"""

# pylint: disable=missing-docstring,import-error,no-member

from typing import Generic, TypeVar

from unknown_module import UnknownBase

T = TypeVar("T")


class UninferableGeneric:
    """Like a generic pydantic model: subscripting it cannot be inferred."""

    def __class_getitem__(cls, item):
        return super().__class_getitem__(item)

    def method_one(self):
        pass

    def method_two(self):
        pass


class SubscriptedChild(UninferableGeneric[int]):
    pass


class GrandChild(SubscriptedChild):
    pass


class Middle(UninferableGeneric[str]):
    def run(self):
        pass


class IndirectChild(Middle):
    pass


class ChildOfUnknown(UnknownBase):
    pass


class InferableGeneric(Generic[T]):  # [too-few-public-methods]
    pass


class InferableSubscriptedChild(InferableGeneric[int]):  # [too-few-public-methods]
    pass
