"""Tests for names assigned twice in a class body without using the first value."""
# pylint: disable=missing-class-docstring, missing-function-docstring
# pylint: disable=too-few-public-methods, invalid-name

from enum import Enum

import attr  # pylint: disable=import-error
import attrs  # pylint: disable=import-error


class Option:
    enabled = "boolean"
    enabled = "scalar"  # [reassigned-before-use]

    size: int = 1
    default = 0
    size: int = 2  # [reassigned-before-use]

    color = "red"
    color = "green"  # [reassigned-before-use]
    color = "blue"  # [reassigned-before-use]

    first = second = 1
    first = 2  # [reassigned-before-use]


@attr.s
class AttrsClassic:
    size = attr.ib()
    size = attr.ib()  # [reassigned-before-use]


@attrs.define
class AttrsModern:
    size: int = 1
    size: int = 2  # [reassigned-before-use]


class Color(Enum):
    RED = 1
    RED = 2  # [reassigned-before-use]


class UsedInMethod:
    name = "first"

    def display(self):
        return self.name

    name = "second"  # [reassigned-before-use]


def function():
    value = 1
    value = 2

    class Local:
        value = 1
        value = 2  # [reassigned-before-use]

    return value, Local


class UsedInBetween:
    numbers = [3, 1, 2]
    numbers = sorted(numbers)

    base = 1
    double = base * 2
    base = 3

    kind = int

    def convert(self, value: kind):
        return value

    kind = str

    state = {}
    state["key"] = 1
    state = {}


class NotAssignedTwice:
    annotated: int
    annotated = 1

    declared = 1
    declared: int

    counter = 1
    counter += 1

    deleted = 1
    del deleted
    deleted = 2

    left, right = 1, 2
    left = 3

    inner = 1
    outer = (inner := 2)
    inner = 3

    method = None

    def method(self):  # pylint: disable=function-redefined
        pass

    method = None


class Conditional:
    debug = False
    if __debug__:
        debug = True
    debug = not debug

    if __debug__:
        level = 1
    else:
        level = 2


class Dummy:
    _ = print("first")
    _ = print("second")

    _private = 1
    _private = 2


VERSION = "1"
VERSION = "2"
