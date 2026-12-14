"""A method replaced on one instance must not change how calls on other
instances are checked.

https://github.com/pylint-dev/pylint/issues/7348
"""

# pylint: disable=missing-class-docstring, missing-function-docstring
# pylint: disable=too-few-public-methods, attribute-defined-outside-init
# pylint: disable=unnecessary-lambda-assignment, arguments-differ, method-hidden

from collections import namedtuple
from typing import Callable, NamedTuple

import attrs  # pylint: disable=import-error


class Foo:
    def method(self):
        pass


class Bar(Foo):
    def method(self, param):
        pass


class TestOne:
    def test(self):
        replaced = Foo()
        replaced.method = lambda x: x


class TestTwo:
    def test(self):
        untouched = Foo()
        untouched.method()
        Foo.method(untouched)
        child = Bar()
        child.method(param=1)


class SameVariable:
    def method(self):
        pass


def same_variable():
    thing = SameVariable()
    thing.method = lambda x: x
    thing.method()  # [no-value-for-parameter]


class SameNameOtherScope:
    def method(self):
        pass


def set_item():
    item = SameNameOtherScope()
    item.method = lambda x: x


def use_item():
    item = SameNameOtherScope()
    item.method()


class Shared:
    def method(self):
        pass


SHARED = Shared()
SHARED.method = lambda x: x


def use_shared():
    SHARED.method()  # [no-value-for-parameter]


class SelfOverride:
    def __init__(self):
        self.method = lambda x: x

    def method(self):
        pass


SelfOverride().method()  # [no-value-for-parameter]


class NoClassMethod:
    pass


def set_extra():
    obj = NoClassMethod()
    obj.extra = lambda x: x


def use_extra():
    other = NoClassMethod()
    other.extra()  # [no-value-for-parameter]


class Helper:
    def method(self):
        pass


class Holder:
    def __init__(self):
        self.helper = Helper()

    def replace(self):
        self.helper.method = lambda x: x
        self.helper.method()  # [no-value-for-parameter]

    def use(self):
        self.helper.method()


class NotCallable:
    def method(self):
        pass


def set_none():
    first = NotCallable()
    first.method = None


def use_not_callable():
    second = NotCallable()
    second.method()


# astroid brains add fake fields to ``instance_attrs``; calling them must not crash.
Point = namedtuple("Point", "x y")
Point(print, 2).x("x")


class Handler(NamedTuple):
    callback: Callable


Handler(print).callback("x")


@attrs.define
class Job:
    run: object = print


Job().run("x")
