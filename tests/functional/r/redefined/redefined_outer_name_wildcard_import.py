"""A wildcard import only binds the names in ``__all__``, if the module has one."""
# pylint: disable=missing-function-docstring,unused-wildcard-import,wildcard-import
from colorsys import *
from stat import *
from tokenize import *  # pylint: disable=redefined-builtin

# pylint: disable=invalid-name


def not_in_dunder_all():
    # https://github.com/pylint-dev/pylint/issues/3089
    ONE_THIRD = 1 / 3
    return ONE_THIRD


def not_in_dunder_all_but_a_builtin(open):  # [redefined-builtin]
    return open


def in_dunder_all():
    rgb_to_yiq = None  # [redefined-outer-name]
    return rgb_to_yiq


def no_dunder_all():
    S_ISDIR = None  # [redefined-outer-name]
    return S_ISDIR


def also_defined_in_this_module():
    ONE_SIXTH = 1 / 6  # [redefined-outer-name]
    return ONE_SIXTH


ONE_SIXTH = 0.17
