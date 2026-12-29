"""Regression test for https://github.com/pylint-dev/pylint/issues/11758

A ``typing.NamedTuple`` with PEP 695 type parameters has the namedtuple API
and can be indexed. Fixed in astroid by pylint-dev/astroid#3476.
"""

# pylint: disable=missing-docstring

from typing import NamedTuple


class Pair[T](NamedTuple):
    left: T
    right: T


fruits = Pair("apple", "banana")
print(fruits._replace(left="cherry"), Pair._fields, fruits._asdict(), fruits[0])
