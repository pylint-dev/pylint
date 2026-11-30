"""Regression test for https://github.com/pylint-dev/pylint/issues/2271

A ``functools.partial`` stored as a class attribute is not bound to the
instance before Python 3.14, so ``self.make_snack(fruit=...)`` does not pass
``fruit`` twice. Fixed in astroid by pylint-dev/astroid#3491.
"""

# pylint: disable=missing-docstring,too-few-public-methods

from functools import partial


def snack(size, fruit):
    return size, fruit


small_snack = partial(snack, "small")


class Lunchbox:
    make_snack = small_snack

    def pack(self):
        fruit = "apple"
        return self.make_snack(fruit=fruit)
