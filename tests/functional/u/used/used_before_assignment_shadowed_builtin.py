"""A builtin can be used until the module defines the same name."""
# pylint: disable=missing-docstring, redefined-builtin, invalid-name
# pylint: disable=function-redefined, too-few-public-methods

_print = print


def print(*args):
    _print("prefix", *args)


_open = open
open = None

_doc = __doc__


def __doc__():
    return _doc


class set(set):
    pass


class CustomError(Exception):
    pass


class Exception(CustomError):
    pass


def defaults(largest=max, kind=int):
    return largest, kind


def max(*args):
    return args


class int:
    base = int
    smallest = min


def min(*args):
    return args


def shadowed_in_function():
    first = sum  # [used-before-assignment]

    def sum():
        return first

    return sum


other = not_a_builtin  # [used-before-assignment]


def not_a_builtin():
    pass
