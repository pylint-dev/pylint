# pylint: disable=missing-docstring


from enum import Enum


class Aaaa: # [too-few-public-methods]

    def __init__(self):
        pass

    def meth1(self):
        print(self)

    def _dontcount(self):
        print(self)


# Don't emit for these cases.
class Klass:
    """docstring"""

    def meth1(self):
        """first"""

    def meth2(self):
        """second"""


class EnoughPublicMethods(Klass):
    """We shouldn't emit too-few-public-methods for this."""


class BossMonster(Enum):
    """An enum does not need methods to be useful."""
    MEGASHARK = 1
    OCTOPUS = 2


class DumbList:
    """A class can define only special methods."""
    def __init__(self, iterable):
        self._list = list(iterable)

    def __len__(self):
        return len(self._list)

    def __getitem__(self, index):
        return self._list[index]


# Properties and descriptors assigned in the class body count as public
# methods, like the methods decorated with ``@property`` (#10348).
def _getter(_self):
    return None


def _make_property():
    return property(_getter)


class _Descriptor:  # [too-few-public-methods]
    def __get__(self, instance, owner=None):
        return self


class PropertyCalls:
    first = property(lambda self: None)
    second = property(_getter)


class PropertyFactory:
    first = _make_property()
    second = _make_property()


class Descriptors:
    first = _Descriptor()
    second: _Descriptor = _Descriptor()


class InheritedDescriptors(Descriptors):
    pass


class MethodAndProperty:
    first = property(_getter)

    def second(self):
        return self


class OneProperty:  # [too-few-public-methods]
    first = property(_getter)


class PrivateProperties:  # [too-few-public-methods]
    _first = property(_getter)
    _second = property(_getter)


class NotDescriptors:  # [too-few-public-methods]
    first = object()
    second = Klass


class OverriddenByData(PropertyCalls):  # [too-few-public-methods]
    first = None
    second = 2


class PropertyOverridingMethod(Aaaa):  # [too-few-public-methods]
    meth1 = property(_getter)


class ReboundToData:  # [too-few-public-methods]
    first = property(_getter)
    second = property(_getter)
    first = None


class ReboundToProperty:
    first = None
    second = property(_getter)
    first = property(_getter)


class PropertyDefinedAfterData:
    first = None
    second = property(_getter)

    @property
    def first(self):  # pylint: disable=function-redefined
        return self


class MethodsAndData:
    first = None

    def second(self):
        return self

    def third(self):
        return self


class StaticAndClassMethods:
    first = staticmethod(_getter)
    second = classmethod(_getter)
