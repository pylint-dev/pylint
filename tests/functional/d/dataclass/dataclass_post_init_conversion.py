"""``__post_init__`` can convert the value given for a field to the annotated type.

https://github.com/pylint-dev/pylint/issues/5810
"""

# pylint: disable=missing-docstring,too-few-public-methods,use-dict-literal

from dataclasses import dataclass
from typing import ClassVar


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y


@dataclass
class Shape:
    mapping: Point
    iterable: Point
    subscript: Point
    annotated: Point
    other: Point

    def __post_init__(self):
        self.mapping = Point(**self.mapping)
        self.iterable = Point(*self.iterable)
        self.subscript = Point(self.subscript[0], self.subscript[1])
        self.annotated: Point = Point(**self.annotated)

        # These do not read the field that they assign.
        self.other = Point(**self.mapping)  # [not-a-mapping]
        self.other = Point(*self.iterable)  # [not-an-iterable]
        self.other = Point(self.subscript[0], 1)  # [unsubscriptable-object]
        point = Point(1, 2)
        self.other = Point(**point)  # [not-a-mapping]
        print(dict(**self.other))  # [not-a-mapping]

    def convert_again(self):
        self.mapping = Point(**self.mapping)  # [not-a-mapping]


SHAPE = Shape({"x": 1, "y": 2}, (1, 2), [1, 2], {"x": 1, "y": 2}, Point(1, 2))


@dataclass
class InheritedField(Shape):
    shape: Shape

    def __post_init__(self):
        self.mapping = Point(**self.mapping)

        # These are not fields of this object.
        self.shape.mapping = Point(**self.shape.mapping)  # [not-a-mapping]
        SHAPE.mapping = Point(**SHAPE.mapping)  # [not-a-mapping]
        self.not_a_field = Point(1, 2)
        self.not_a_field = Point(**self.not_a_field)  # [not-a-mapping]


@dataclass
class ClassAttributes:
    name: str
    no_annotation = Point(1, 2)
    class_var: ClassVar[Point] = Point(1, 2)

    def __post_init__(self):
        self.no_annotation = Point(**self.no_annotation)  # [not-a-mapping]
        self.class_var = Point(**self.class_var)  # [not-a-mapping]


@dataclass
class NotAMethod:
    point: Point

    class __post_init__:  # pylint: disable=invalid-name
        SHAPE.mapping = Point(**SHAPE.mapping)  # [not-a-mapping]


class NotADataclass:
    def __init__(self):
        self.point = Point(1, 2)

    def __post_init__(self):
        self.point = Point(**self.point)  # [not-a-mapping]


def __post_init__():
    SHAPE.mapping = Point(**SHAPE.mapping)  # [not-a-mapping]
