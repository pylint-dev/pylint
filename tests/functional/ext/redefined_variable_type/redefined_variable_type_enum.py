"""The members of an enum have the same type.

https://github.com/pylint-dev/pylint/issues/8955
"""

# pylint: disable=missing-docstring

from enum import Enum, IntEnum


class Color(Enum):
    RED = 1
    BLUE = 2


class Mode(IntEnum):
    ON = 1
    OFF: int = 2


Circle = type("Circle", (), {})
Square = type("Square", (), {})


def members_of_one_enum(condition):
    color = Color.RED
    if condition:
        color = Color.BLUE
    mode = Mode.ON
    mode = Mode.OFF
    mode = Mode(1)
    return color, mode


def members_of_two_enums():
    setting = Color.RED
    setting = Mode.ON  # [redefined-variable-type]
    number = Mode.ON
    number = 1  # [redefined-variable-type]
    return setting, number


def instances_of_assigned_classes():
    shape = Circle()
    shape = Square()  # [redefined-variable-type]
    return shape
