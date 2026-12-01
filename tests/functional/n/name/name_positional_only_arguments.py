"""Positional-only arguments are checked for naming style."""
# pylint: disable=missing-function-docstring


def valid(argument, /):
    return argument


def invalid(NUMBER_OF_MEOW, /):  # [invalid-name]
    NUMBER_OF_MEOW += 1


def disallowed(foo, /):  # [disallowed-name]
    return foo


class Example:
    """Class with a positional-only ``self``."""

    # pylint: disable=too-few-public-methods
    def method(self, /, GOOD_ARGUMENT):  # [invalid-name]
        return GOOD_ARGUMENT
