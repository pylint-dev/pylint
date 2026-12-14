"""A metaclass attribute that cannot be inferred must not crash the checker."""

# pylint: disable=missing-docstring,too-few-public-methods,undefined-variable

globals()["HOOKS"] = (None, None)


class Meta(type):
    __reversed__, _ = HOOKS


class Widget(metaclass=Meta):
    pass


try:
    reversed(Widget)
except TypeError:
    pass
