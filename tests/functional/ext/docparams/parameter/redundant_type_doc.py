"""Parameter types written in both a signature and a docstring."""


def greet(name: str) -> str:  # [redundant-type-doc]
    """Greet a visitor.

    Args:
        name (str): Visitor's name.

    Returns:
        str: A greeting.
    """
    return f"Hello {name}"


def format_value(prefix, /, value: float, *, digits: int):  # [redundant-type-doc]
    """Format a number.

    :param str prefix: Label for the number.
    :param value: Number to format.
    :type value: float
    :param int digits: Number of decimal places.
    """
    return f"{prefix}{value:.{digits}f}"


def scale(width: int, height: int, /, factor):  # [redundant-type-doc]
    """Scale a rectangle.

    Parameters
    ----------
    width, height : int
        Dimensions in pixels.
    factor : float
        Scale factor.
    """
    return width * factor, height * factor


def collect(*items: str, **options: int):  # [redundant-type-doc]
    """Collect inputs.

    Args:
        *items (str): Items to collect.
        **options (int): Options.
    """
    return items, options


def separate_sources(name: str, age, *items, **options):
    """Document types only when the signature lacks them.

    Args:
        name: Visitor's name.
        age (int): Visitor's age.
        *items (str): Items to collect.
        **options (int): Options.
    """
    return name, age, items, options


def ignored(_unused: str):
    """Ignore a placeholder.

    :param str _unused: Reserved.
    """


def type_comment(value):
    # type: (int) -> int
    """Double a number.

    :param int value: Number to double.
    """
    return 2 * value


def suppressed(value: int):  # pylint: disable=redundant-type-doc
    """Double a number.

    :param int value: Number to double.
    """
    return 2 * value


def gather(*_items: str, reserved: int, **_options: int):
    """Ignore variadic placeholders.

    Args:
        *_items (str): Reserved items.
        reserved (int): Ignored by the configured pattern.
        **_options (int): Reserved options.
    """
