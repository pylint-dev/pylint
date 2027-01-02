# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Regression test for https://github.com/pylint-dev/pylint/issues/5705

``__slots__`` are known when a base class from ``collections.abc`` is subscripted
with a ``TypeVar``.
"""

# pylint: disable=missing-docstring,too-few-public-methods,abstract-method
from collections import abc
from typing import TypeVar

_T = TypeVar("_T")


class IterableData(abc.Iterable[_T]):
    __slots__ = {"_data"}

    def __init__(self, elements):
        self._data = list(elements)


class ContainerData(abc.Container[_T]):
    __slots__ = {"_data"}

    def __init__(self, elements):
        self._data = list(elements)
