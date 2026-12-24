"""A wildcard import also binds the submodules that its package imports.

Regression test for https://github.com/pylint-dev/pylint/issues/2222.
"""
# pylint: disable=too-few-public-methods, unused-wildcard-import, wildcard-import, wrong-import-position

print(imported)  # [undefined-variable]

from ._wildcard_package import *

print(imported.VALUE)
print(not_imported)  # [undefined-variable]
print(_private)  # [undefined-variable]


class UsedInMetaclass(metaclass=imported.Meta):
    """The names of a metaclass are checked separately."""
