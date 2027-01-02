"""Since Python 3.13, ``classmethod`` can't wrap a ``property`` anymore: accessing the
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
