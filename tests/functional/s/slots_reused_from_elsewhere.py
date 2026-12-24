"""Messages about ``__slots__`` reused from another class or a constant are
reported on the ``__slots__`` of the class being checked, not on the place the
value was first defined.
"""
# pylint: disable=too-few-public-methods, missing-class-docstring

SHARED_SLOTS = ("name", 1)


class Point:
    __slots__ = ("cache", "x", "y")


class Base:
    __slots__ = ("cache",)


class Labelled(Base):
    __slots__ = Point.__slots__  # [redefined-slots-in-subclass]


class WithClassVariable:
    x = 0
    __slots__ = Point.__slots__  # [class-variable-slots-conflict]


class FromConstant:
    __slots__ = SHARED_SLOTS  # [invalid-slots-object]
