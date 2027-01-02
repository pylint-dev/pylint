"""Before Python 3.9, ``classmethod`` can't wrap a ``property`` yet: accessing the
attribute on the class gives a bound method.
"""

# pylint: disable=missing-docstring,too-few-public-methods,pointless-statement


class ClassProperties:
    @classmethod
    @property
    def pair(cls):
        return 0, 42


FIRST, SECOND = ClassProperties.pair  # [unpacking-non-sequence]
ClassProperties.pair[0]  # [unsubscriptable-object]
