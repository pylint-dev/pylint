"""A bare annotation in a class body does not bind the name, so a later
use in the class body falls back to the module-level name.
See https://github.com/pylint-dev/pylint/issues/6748"""
# pylint: disable=too-few-public-methods
import collections
from dataclasses import dataclass


@dataclass
class Shadow:
    """The field named like the module does not hide it for the next field."""

    collections: collections.deque
    other: collections.defaultdict


class PlainShadow:
    """Same thing without the dataclass decorator."""

    collections: collections.deque
    other = collections.OrderedDict()


class MethodDefaults:
    """Defaults and annotations of methods are evaluated in the class body too."""

    collections: collections.deque

    def method(self, value=collections.Counter) -> collections.ChainMap:
        """Uses the module for the default and the return annotation."""
        return value


class NoOuterBinding:
    """There is nothing to fall back to, so this is a NameError at runtime."""

    missing: int
    other = missing  # [used-before-assignment]


class AssignedLater:
    """A value assigned in the class body is used, not the module."""

    collections: type
    collections = dict
    other = collections()


class BoundAfterClass:
    """The module-level name is only bound after the class body runs."""

    DEFINED_LATER: int
    other = DEFINED_LATER  # [used-before-assignment]


DEFINED_LATER = 1
print(Shadow(collections.deque(), collections.defaultdict()))
