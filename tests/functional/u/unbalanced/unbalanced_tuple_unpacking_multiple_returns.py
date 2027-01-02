"""Check that a call to a function with several returns is not reported."""
# pylint: disable=missing-function-docstring,missing-module-docstring


def split_like(values):
    if len(values) == 1:
        return [values]
    return values


def unpack_from_multiple_returns():
    first, second = split_like([1, 2])
    return first + second


def single_return():
    return [1]


def unpack_from_single_return():
    first, second = single_return()  # [unbalanced-tuple-unpacking]
    return first, second
