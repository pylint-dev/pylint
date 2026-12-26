"""A name matching ``dummy-variables-rgx`` still shadows an imported name,
see https://github.com/pylint-dev/pylint/issues/8923.
"""
# pylint: disable=missing-function-docstring, unused-variable, unused-argument
# pylint: disable=invalid-name, not-callable, too-few-public-methods, no-member
import math as _math
from gettext import gettext as _

_unused = 1


def _helper():
    return 1


def translate():
    value, _ = 1, 2  # [redefined-outer-name]
    return _("hello"), value


def callback(_, *_math):
    # Arguments follow ``ignored-argument-names``.
    return _


class MyClass:
    """Shadow a name from a plain ``import``."""

    def method(self):
        _math = 123  # [redefined-outer-name]
        return _math.fabs(-123)


def shadow_dummy_assignment():
    _unused = 2
    return _unused


def shadow_function():
    # Not an import: a dummy name for a function is common,
    # like ``def _`` with ``functools.singledispatch``.
    _helper = 2
    return _helper
