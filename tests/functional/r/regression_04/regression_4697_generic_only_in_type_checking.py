# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Regression test for https://github.com/pylint-dev/pylint/issues/4697

A class that is only subscripted under ``TYPE_CHECKING`` can be used as a base class.
"""

# pylint: disable=missing-docstring,too-few-public-methods
import typing


class QuerySet:
    def __class_getitem__(cls, _item):
        return cls


if typing.TYPE_CHECKING:
    QuerySetBase = QuerySet[int]
else:
    QuerySetBase = QuerySet


class FruitQuerySet(QuerySetBase):
    pass


class NotAClass(QuerySet()):  # [inherit-non-class]
    pass
