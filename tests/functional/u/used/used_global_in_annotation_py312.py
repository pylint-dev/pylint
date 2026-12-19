"""Tests for used-global-in-annotation with PEP 695 syntax."""
# pylint: disable=missing-docstring, global-statement, unused-argument, unused-variable, invalid-name

Alias = int


def pep695_bound[T: Alias](x: T) -> T:  # [used-global-in-annotation]
    global Alias
    Alias = str
    return x


def pep695_alias() -> None:
    type LocalAlias = Alias  # [used-global-in-annotation]
    global Alias
    Alias = str
