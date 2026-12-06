"""Regression test for https://github.com/pylint-dev/pylint/issues/11119

A classmethod constructor that returns ``cls()`` and is overridden in a
subclass through ``super().create()`` returns an instance of the subclass, so
the subclass's own methods are members of the result.
Fixed in astroid by pylint-dev/astroid#2936.
"""

# pylint: disable=missing-docstring,too-few-public-methods

import typing


class Base:
    @classmethod
    def create(cls) -> typing.Self:
        return cls()


class Child(Base):
    @classmethod
    def create(cls) -> typing.Self:
        return super().create()

    def new_method(self):
        return self


class UntypedBase:
    @classmethod
    def create(cls):
        return cls()


class UntypedChild(UntypedBase):
    @classmethod
    def create(cls):
        return super().create()

    def new_method(self):
        return self


Child.create().new_method()
UntypedChild.create().new_method()
