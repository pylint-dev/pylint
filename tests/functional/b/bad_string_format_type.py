"""Tests for bad string format type"""
# pylint: disable=consider-using-f-string, pointless-statement

# Test formatting of bytes
b"test".format(1, 2) # [no-member]

# Test format types
"%s" % 1
"%d" % 1
"%f" % 1
"%s" % 1
"%(key)s" % {"key": 1}
"%d" % 1
"%(key)d" % {"key": 1}
"%f" % 1
"%(key)f" % {"key": 1}
"%d" % 1.1
"%(key)d" % {"key": 1.1}
"%s" % []
"%(key)s" % {"key": []}
"%s" % None
"%(key)s" % {"key": None}

# ``%i`` and ``%u`` accept a float (truncated like ``%d``); ``%a`` accepts any
# type just like ``%s``/``%r``. None of the following are errors.
"%i" % 1.1
"%u" % 1.1
"%a" % 1.1
"%a" % "abc"
"%(key)i" % {"key": 1.1}

# Test incorrect format types
"%d" % "1"  # [bad-string-format-type]
"%(key)d" % {"key": "1"}  # [bad-string-format-type]
"%x" % 1.1  # [bad-string-format-type]
"%(key)x" % {"key": 1.1}  # [bad-string-format-type]
"%d" % []  # [bad-string-format-type]
"%(key)d" % {"key": []}  # [bad-string-format-type]

WORD = "abc"
"%d" % WORD  # [bad-string-format-type]
"%d %s" % (WORD, WORD)  # [bad-string-format-type]

VALUES_TO_FORMAT = (1, "2", 3.0)
"%d %s %f" % VALUES_TO_FORMAT
"%d %d %f" % VALUES_TO_FORMAT  # [bad-string-format-type]


def test_format(my_input_value, my_other_input_value):
    """In some cases it is not possible to determine the content of the input variable.
    Pylint must not crash or yield false positives in such cases.
    """
    print("%d" % my_input_value)
    print("%d %s" % (my_input_value, my_other_input_value))
    to_be_formatted = (my_input_value, my_other_input_value)
    print("%d %s" % to_be_formatted)


# Subclasses of the builtin types format like their base type
# pylint: disable=wrong-import-position, missing-class-docstring, expression-not-assigned
import enum
from fractions import Fraction
from unittest.mock import MagicMock

from missing import Number  # [import-error]


class Color(enum.IntEnum):
    RED = 1


class MyFloat(float):
    pass


"%i" % True
"%d %x" % (Color.RED, Color.RED)
"%f %d" % (MyFloat(1.5), MyFloat(1.5))
"%x %s" % (MyFloat(1.5), "a")  # [bad-string-format-type]


# Other classes format like a number if they have the right special method
# pylint: disable=too-few-public-methods, missing-function-docstring
class HasFloat:
    def __float__(self):
        return 1.5


class HasInt:
    def __int__(self):
        return 1


class HasIndex:
    def __index__(self):
        return 65


class SubIndex(HasIndex):
    pass


class NoFloat(HasFloat):
    __float__ = None


class UnknownBase(Number):
    pass


"%.2f %d" % (Fraction(1, 3), Fraction(7, 2))
"%(ratio).1f" % {"ratio": Fraction(1, 3)}
"%e %f %g" % (HasFloat(), HasFloat(), HasFloat())
"%d %i %u" % (HasInt(), HasInt(), HasInt())
"%d %f %o" % (HasIndex(), HasIndex(), HasIndex())
"%x %c" % (HasIndex(), SubIndex())
"%d %f" % (UnknownBase(), UnknownBase())
"%d %f" % (MagicMock(), MagicMock())
"%x %s" % (Fraction(1, 3), "a")  # [bad-string-format-type]
"%d %s" % (HasFloat(), "a")  # [bad-string-format-type]
"%f %s" % (HasInt(), "a")  # [bad-string-format-type]
"%x %s" % (HasInt(), "a")  # [bad-string-format-type]
"%f %s" % (NoFloat(), "a")  # [bad-string-format-type]
"%f %s" % (None, "a")  # [bad-string-format-type]
"%(key)%" % {"key": HasFloat()}  # [bad-string-format-type]
