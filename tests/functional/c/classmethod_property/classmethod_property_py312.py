"""From Python 3.9 to 3.12, ``classmethod`` can wrap a ``property``: accessing the attribute
on the class gives the value returned by the function, not the property.

https://github.com/pylint-dev/pylint/issues/4803
https://github.com/pylint-dev/pylint/issues/5699
"""

# pylint: disable=missing-docstring,too-few-public-methods,pointless-statement,use-dict-literal


def same(function):
    return function


class ClassProperties:
    @classmethod
    @property
    def pair(cls):
        return 0, 42

    @classmethod
    @property
    def mapping(cls):
        return {"a": 1}

    @property
    def only_property(self):
        return 0, 42

    @property
    @classmethod
    def wrong_order(cls):
        return 0, 42

    @same
    @property
    def other_decorator(self):
        return 0, 42

    def _get_pair(self):
        return 0, 42

    assigned = property(_get_pair)


FIRST, SECOND = ClassProperties.pair
ClassProperties.pair[0]
ClassProperties.mapping["a"] = 2
del ClassProperties.mapping["a"]
print(*ClassProperties.pair)
print(dict(**ClassProperties.mapping))
print(0 in ClassProperties.pair)

# The class gives the property itself for the others.
THIRD, FOURTH = ClassProperties.only_property  # [unpacking-non-sequence]
ClassProperties.only_property[0]  # [unsubscriptable-object]
print(*ClassProperties.only_property)  # [not-an-iterable]
print(dict(**ClassProperties.only_property))  # [not-a-mapping]
print(0 in ClassProperties.only_property)  # [unsupported-membership-test]
FIFTH, SIXTH = ClassProperties.wrong_order  # [unpacking-non-sequence]
SEVENTH, EIGHTH = ClassProperties.other_decorator  # [unpacking-non-sequence]
NINTH, TENTH = ClassProperties.assigned  # [unpacking-non-sequence]
