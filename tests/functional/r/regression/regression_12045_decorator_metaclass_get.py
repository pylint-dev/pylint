"""Regression test for metaclass __get__ inference crash."""
# pylint: disable=missing-function-docstring,too-few-public-methods,unused-argument,undefined-variable,missing-class-docstring
globals()["PAIR"] = (None, None)


class Meta(type):
    __get__, _unused = PAIR


class Deco(metaclass=Meta):
    def __init__(self, func):
        self.func = func


class Widget:
    @Deco
    def method(self):
        pass
