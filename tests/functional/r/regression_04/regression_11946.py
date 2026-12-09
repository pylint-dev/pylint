"""Regression test for https://github.com/pylint-dev/pylint/issues/11946

An attribute assigned on a metaclass that cannot be inferred made the metaclass
lookup raise ``InferenceError`` while checking for protected attribute access.
"""

# pylint: disable=undefined-variable,too-few-public-methods,missing-class-docstring


class Meta(type):
    pass


Meta.x, _ = foo


class Parent:
    _a = 1


class Child(metaclass=Meta):
    x = Parent._a  # [protected-access]
