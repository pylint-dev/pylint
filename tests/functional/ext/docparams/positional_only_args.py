"""Regression test for positional-only parameter annotations."""
# pylint: disable=missing-function-docstring


def func(param1, /, param2: int):
    """Does nothing.

    :param param1: A parameter.
    :type param1: str
    :param param2: A parameter.
    :type param2: int
    """
    _ = param1, param2
