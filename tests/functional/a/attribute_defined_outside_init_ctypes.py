"""The fields of a ``ctypes.Structure`` are attributes of its instances.

See https://github.com/pylint-dev/pylint/issues/8300
"""

# pylint: disable=missing-class-docstring,too-few-public-methods

import ctypes


class Child(ctypes.Structure):
    _fields_ = [("member", ctypes.c_uint8)]


child = Child()
child.member = 42
