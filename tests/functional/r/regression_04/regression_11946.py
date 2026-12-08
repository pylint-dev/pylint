"""Regression test for https://github.com/pylint-dev/pylint/issues/11946

An attribute assigned on ``object`` that cannot be inferred made the metaclass
lookup raise ``InferenceError`` while checking for protected attribute access.
"""

# pylint: disable=undefined-variable,no-member,too-few-public-methods,missing-class-docstring

object.x, _ = foo


class C:
    x = object._a  # [protected-access]
