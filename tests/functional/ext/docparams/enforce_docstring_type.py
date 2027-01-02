"""Enforce a docstring style without mistaking the fallback for a match."""

# pylint: disable=missing-function-docstring,too-few-public-methods


def google_style(value):
    """Print a value.

    Args:
        value (int): The value to print.
    """
    print(value)


def numpy_style(value):  # [wrong-docstring-type]
    """Print a value.

    Parameters
    ----------
    value : int
        The value to print.
    """
    print(value)


async def sphinx_style(value):  # [wrong-docstring-type]
    """Print a value.

    :param int value: The value to print.
    """
    print(value)


def _ignored(value):
    """:param int value: The value to print."""
    print(value)


def plain_text():
    """No style-specific sections."""
    print(1)


def undocumented():
    print(1)


class EpytextStyle:  # [wrong-docstring-type]
    """Store a value.

    @param value: The value to store.
    @type value: int
    """

    def __init__(self, value):
        self.value = value


class _Ignored:
    """:param int value: The value to store."""


class Undocumented:  # [missing-class-docstring]
    first = 1
    second = 2


class Short:
    """:param value: A short class."""


def ambiguous(value: int):
    """No unique style.

    :param value: A value.
    @param value: A value.
    """
    print(value)
