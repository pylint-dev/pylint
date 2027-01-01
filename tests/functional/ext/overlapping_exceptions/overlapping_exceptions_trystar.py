"""Test that ``overlapping-except`` is raised for ``except*`` handlers."""

# pylint: disable=missing-docstring


class SomeException(Exception):
    pass


class SubclassException(SomeException):
    pass


AliasException = SomeException

try:
    pass
except* (SomeException, SomeException):  # [overlapping-except]
    pass

try:
    pass
except* (SomeException, SubclassException):  # [overlapping-except]
    pass

try:
    pass
except* (SomeException, AliasException):  # [overlapping-except]
    pass

try:
    pass
except* SomeException:
    pass
except* (ValueError, TypeError):
    pass
