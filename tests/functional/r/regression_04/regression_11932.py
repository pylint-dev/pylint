"""Regression test for https://github.com/pylint-dev/pylint/issues/11932

An attribute assigned on ``GenericAlias`` that cannot be inferred made the
metaclass lookup raise ``InferenceError`` while checking ``ChainMap``.
"""

# pylint: disable=undefined-variable

from collections import ChainMap
from types import GenericAlias

for GenericAlias.__getitem__ in _:
    pass

for i in ChainMap:
    pass
