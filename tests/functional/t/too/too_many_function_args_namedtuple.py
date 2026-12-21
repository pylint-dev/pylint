"""Test too-many-function-args for collections.namedtuple and typing.NamedTuple.

See https://github.com/pylint-dev/pylint/issues/1925
"""
# pylint: disable=missing-class-docstring,missing-function-docstring,too-few-public-methods,invalid-name

from collections import namedtuple
from enum import Enum
from typing import NamedTuple

Herring = namedtuple("Herring", "x y")
Herring(1, 2)
Herring(1, y=2)
Herring(1, 2, 3)  # [too-many-function-args]
Herring(1, 2, 3, **{})  # [too-many-function-args]


def unpack_args(args):
    return Herring(*args)


WithDefault = namedtuple("WithDefault", "x y", defaults=(1,))
WithDefault(1)
WithDefault(1, 2)
WithDefault(1, 2, 3)  # [too-many-function-args]

Empty = namedtuple("Empty", [])
Empty()
Empty(1)  # [too-many-function-args]


class Whale(Enum):
    herring = Herring(1, 2, 3)  # [too-many-function-args]


class TwoDPoint(NamedTuple):
    x: int
    y: int


TwoDPoint(1, 2)
TwoDPoint(1, 2, 3)  # [too-many-function-args]


class Mathematician(Enum):
    class InnerPoint(NamedTuple):
        x: int
        y: int

    v = InnerPoint(1, 2, 3)  # [too-many-function-args]


class ThreeDMathematician(Enum):
    v = TwoDPoint(1, 2, 3)  # [too-many-function-args]


FuncPoint = NamedTuple("FuncPoint", [("x", int), ("y", int)])
FuncPoint(1, 2)
FuncPoint(1, 2, 3)  # [too-many-function-args]


class SubNoNew(TwoDPoint):
    pass


SubNoNew(1, 2)
SubNoNew(1, 2, 3)  # [too-many-function-args]


class SubWithNew(TwoDPoint):
    def __new__(cls, x, y, extra):  # pylint: disable=unused-argument
        return super().__new__(cls, x, y)


SubWithNew(1, 2, 3)
SubWithNew(1, 2, 3, 4)  # [too-many-function-args]


class PlainClass:
    pass


PlainClass()


class PlainTuple(tuple):
    pass


PlainTuple((1, 2))


def make_dynamic_fields_tuple(fields):
    class DynamicFieldsTuple(tuple):
        _fields = fields

        @classmethod
        def _make(cls, iterable):
            return cls(iterable)

        def _replace(self, **kwargs):  # pylint: disable=unused-argument
            return self

        def _asdict(self):
            return {}

    return DynamicFieldsTuple((1, 2))
