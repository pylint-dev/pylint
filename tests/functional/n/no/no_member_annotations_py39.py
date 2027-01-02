"""Emit no-member for __annotations__ on classes without annotations when py-version < 3.10."""
# pylint: disable=missing-docstring,too-few-public-methods,expression-not-assigned
from dataclasses import dataclass


class Empty:
    pass


class Annotated:
    x: int = 1


class SubAnnotated(Annotated):
    pass


class Explicit:
    __annotations__ = {}


class Dynamic:
    def __init__(self):
        self.__annotations__ = {}


class MethodAnnotated:
    def method(self):
        x: int = 1
        return x


@dataclass
class EmptyDataclass:
    pass


def func():
    pass


my_dict = {}
_ = my_dict.__annotations__  # [no-member]
_ = Empty.__annotations__  # [no-member]
_ = Empty().__annotations__  # [no-member]
_ = MethodAnnotated.__annotations__  # [no-member]
_ = Annotated.__annotations__
_ = Annotated().__annotations__
_ = SubAnnotated.__annotations__
_ = SubAnnotated().__annotations__
_ = Explicit.__annotations__
_ = Explicit().__annotations__
_ = Dynamic().__annotations__
_ = EmptyDataclass.__annotations__
_ = func.__annotations__
