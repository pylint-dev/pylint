"""A function wrapped by a descriptor class decorator is not the attribute value.

https://github.com/pylint-dev/pylint/issues/10144
"""

# pylint: disable=missing-docstring,too-few-public-methods,invalid-name

from typing import Any, Callable


class descriptor_property:
    def __init__(self, fget: Callable[[Any], Any]) -> None:
        self.fget = fget

    def __get__(self, instance, objtype=None):
        return self.fget(instance)


class sub_descriptor_property(descriptor_property):
    pass


def wrap(function):
    return descriptor_property(function)


class Model:
    @descriptor_property
    def fields(self):
        return {"a": 1}

    @sub_descriptor_property
    def inherited_fields(self):
        return {"a": 1}

    @wrap
    def names(self):
        return ["a"]

    @classmethod
    def from_cls(cls):
        return [cls]

    @classmethod
    @descriptor_property
    def classmethod_over_descriptor(cls):
        return [cls]

    @staticmethod
    def static():
        return [1]

    def plain(self):
        return [self]


for _ in Model().fields:
    pass
for _ in Model().names:
    pass
for _ in Model.classmethod_over_descriptor:
    pass
print(*Model().names)
print({**Model().fields})
print(**Model().fields)
print([name.upper() for name in Model().names])
print("a" in Model().fields)
print("a" in Model().names)
print(Model().names[0])
print(Model().fields["a"])
print(Model().inherited_fields["a"])

for _ in Model.from_cls:  # [not-an-iterable]
    pass
for _ in Model.static:  # [not-an-iterable]
    pass
for _ in Model().plain:  # [not-an-iterable]
    pass
print("a" in Model.from_cls)  # [unsupported-membership-test]
print(**Model.from_cls)  # [not-a-mapping]
