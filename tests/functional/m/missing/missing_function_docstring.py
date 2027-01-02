"""Tests for missing-function-docstring"""
# pylint: disable=unused-argument, missing-class-docstring, too-few-public-methods, unused-variable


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


def starts_with_str_method_call(option):  # [missing-function-docstring]
    "abc".index(option)


OPTIONS = "abc"


def starts_with_str_method_call_on_name(option):  # [missing-function-docstring]
    OPTIONS.index(option)
