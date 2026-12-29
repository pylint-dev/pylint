"""Regression test for https://github.com/pylint-dev/pylint/issues/11929

The first element of a comprehension target can be an attribute, which has
no ``name`` attribute; the unnecessary-dict-index-lookup check must not
assume it is a ``Name``.
"""

# pylint: disable=missing-docstring,invalid-name,unused-variable,expression-not-assigned,too-few-public-methods

DATA = {1: 2}


class Holder:
    key = 0


holder = Holder()

[print(DATA[v]) for holder.key, v in DATA.items()]
