"""A class used as a method decorator whose metaclass sets ``__get__`` or
``__set__`` to a value that cannot be inferred made the metaclass lookup raise
``InferenceError``, which crashed the method-hidden check.
"""

# pylint: disable=missing-docstring,undefined-variable,too-few-public-methods

globals()["PAIR"] = (None, None)


class GetMeta(type):
    __get__, _unused = PAIR


class GetDeco(metaclass=GetMeta):
    def __init__(self, func):
        self.func = func


class SetMeta(type):
    def __get__(cls, _obj, _objtype=None):
        return cls

    __set__, _unused = PAIR


class SetDeco(metaclass=SetMeta):
    def __init__(self, func):
        self.func = func


class Widget:
    @GetDeco
    def method(self):
        return 1

    @SetDeco
    def other_method(self):
        return 2
