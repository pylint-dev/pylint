"""Tests for redundant-type-conversion (R1740)."""
# pylint: disable=missing-docstring, invalid-name, too-few-public-methods, unnecessary-dunder-call, too-many-locals, unused-argument

import builtins
import math
from enum import IntEnum


class MyInt(int):
    pass


class Status(IntEnum):
    OK = 1


def returns_int():
    return 10


def maybe_float(flag, val):
    num = 1 if flag else 1.5
    return int(num) + int(val)


def valid_conversions(x, items, ch, args):
    a = int("42")
    b = int("ff", 16)
    c = int("10", base=2)
    d = int()
    e = int(*args)
    f = int(True)
    g = int(Status.OK)
    h = int(MyInt(1))
    i = int(round(x, 2))
    j = float(1)
    k = str(1)
    m = str(b"abc", encoding="utf-8")
    n = bool(1)
    return (a, b, c, d, e, f, g, h, i, j, k, m, n)


def not_a_builtin_class(x):
    fn = lambda val: val  # pylint: disable=unnecessary-lambda-assignment
    return fn(1) + int(x)


def shadowed_builtin():
    def int(val):  # pylint: disable=redefined-builtin
        return val

    return int(1)


def redundant_cases(x, items, ch):
    a = int(1)  # [redundant-type-conversion]
    b = builtins.int(2)  # [redundant-type-conversion]
    c = float(1.5)  # [redundant-type-conversion]
    d = str("hello")  # [redundant-type-conversion]
    e = bool(True)  # [redundant-type-conversion]

    f = int(math.ceil(x))  # [redundant-type-conversion]
    g = int(math.floor(x))  # [redundant-type-conversion]
    h = int(math.trunc(x))  # [redundant-type-conversion]
    i = int(len(items))  # [redundant-type-conversion]
    j = int(ord(ch))  # [redundant-type-conversion]
    k = int(round(x))  # [redundant-type-conversion]
    m = int(int(x))  # [redundant-type-conversion]
    n = int(returns_int())  # [redundant-type-conversion]

    num = 5
    o = int(num)  # [redundant-type-conversion]

    p = float(float(x))  # [redundant-type-conversion]
    q = str(f"value={x}")  # [redundant-type-conversion]
    r = str(repr(x))  # [redundant-type-conversion]
    s = str(str(x))  # [redundant-type-conversion]
    t = bool(not x)  # [redundant-type-conversion]
    u = bool(isinstance(x, int))  # [redundant-type-conversion]
    v = bool(bool(x))  # [redundant-type-conversion]
    return (a, b, c, d, e, f, g, h, i, j, k, m, n, o, p, q, r, s, t, u, v)
