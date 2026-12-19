"""Regression test for https://github.com/pylint-dev/pylint/issues/10670

Calling the ``__new__`` of a C type (``datetime.datetime`` on Python 3.11,
``array.array`` on every version) with the class and extra arguments is valid.
Fixed in astroid by pylint-dev/astroid#3238.
"""

# pylint: disable=missing-docstring,too-few-public-methods,too-many-arguments,too-many-positional-arguments,signature-differs

import array
import datetime
from typing import Self


class MyDateTime(datetime.datetime):
    def __new__(
        cls,
        first_arg: object,
        month: int | None = None,
        day: int | None = None,
        hour: int = 0,
        minute: int = 0,
        second: int = 0,
        microsecond: int = 0,
    ) -> Self:
        return super().__new__(
            cls, first_arg, month, day, hour, minute, second, microsecond
        )


class ByteArray(array.array):
    def __new__(cls, data):
        return array.array.__new__(cls, "b", data)
