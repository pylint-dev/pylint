"""Tests for missing-function-docstring"""
# pylint: disable=unused-argument, missing-class-docstring, too-few-public-methods, unused-variable
import typing

from missing_module import Unknown  # pylint: disable=import-error


def func(tion):  # [missing-function-docstring]
    pass


def func_two(tion):
    """Documented"""

    def inner(fun):
        # Not documented
        pass


class MyClass:
    def __init__(self, my_param: int) -> None:  # [missing-function-docstring]
        pass


# Regression test for https://github.com/pylint-dev/pylint/issues/7934
T = typing.TypeVar("T")
U = typing.TypeVar("U")


class Parent(typing.Generic[T]):
    def method(self):
        """Documented"""


class TwoParamParent(typing.Generic[T, U]):
    def other_method(self):
        """Documented"""


FunctionalTypedDict = typing.TypedDict("FunctionalTypedDict", {"a": int})


class TypedDictChild(Parent[FunctionalTypedDict]):
    def method(self):
        pass


class Child(Parent[Unknown]):
    def method(self):
        pass

    def new_method(self):  # [missing-function-docstring]
        pass


class GrandChild(Child):
    def method(self):
        pass


class UndocumentedChild(Parent[Unknown]):
    pass


class IndirectChild(UndocumentedChild):
    def method(self):
        pass


class NestedSubscriptChild(TwoParamParent[T, int][Unknown]):
    def other_method(self):
        pass


class MultipleParentsChild(Parent[Unknown], TwoParamParent[Unknown, int]):
    def method(self):
        pass

    def other_method(self):
        pass

    def new_method(self):  # [missing-function-docstring]
        pass


class Subscriptable:
    def __getitem__(self, item):
        """Documented"""
        raise NotImplementedError


SUBSCRIPTABLE = Subscriptable()


class NonClassSubscriptChild(SUBSCRIPTABLE[Unknown]):
    def method(self):  # [missing-function-docstring]
        pass
