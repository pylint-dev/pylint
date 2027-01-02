"""Tests for invalid isinstance with compound types"""
# pylint: disable=too-few-public-methods

import collections.abc
import typing

# True negatives
isinstance(0, int | str)
isinstance(0, int | int | int)
isinstance(0, int | str | list | float)
isinstance(0, (int | str) | (list | float))
isinstance(0, int | None)
isinstance(0, None | int)

IntOrStr = int | str
isinstance(0, IntOrStr)
IntOrNone = int | None
isinstance(0, IntOrNone)
ListOrDict = list | dict
isinstance(0, (float | ListOrDict) | IntOrStr)

# Subscripts that are valid at runtime
isinstance(0, typing.Union[int, str])
isinstance(0, typing.Optional[int])
CLASSES = (int, str)
isinstance(0, CLASSES[0])

# True positives
isinstance(0, int | 5)  # [isinstance-second-argument-not-valid-type]
isinstance(0, str | 5 | int)  # [isinstance-second-argument-not-valid-type]
INT = 5
isinstance(0, INT | int)  # [isinstance-second-argument-not-valid-type]

# Parameterized generics raise a TypeError at runtime
T = typing.TypeVar("T")


class Box(typing.Generic[T]):
    """A generic class."""


isinstance(0, list[int])  # [isinstance-second-argument-not-valid-type]
isinstance(0, typing.List[int])  # [isinstance-second-argument-not-valid-type]
isinstance(0, collections.abc.Iterable[int])  # [isinstance-second-argument-not-valid-type]
isinstance(0, Box[int])  # [isinstance-second-argument-not-valid-type]
isinstance(0, list[int] | None)  # [isinstance-second-argument-not-valid-type]
isinstance(0, (list[int], str))  # [isinstance-second-argument-not-valid-type]


# FALSE NEGATIVES

# astroid infers the alias to the plain class ``list``, so the subscript
# is lost and no warning is raised (yet).
ListOfInts = list[int]
isinstance(0, ListOfInts)
