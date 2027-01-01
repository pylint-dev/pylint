"""Test ``inconsistent-return-statements`` with ``try/except*`` blocks."""

# pylint: disable=missing-docstring, try-except-raise


def falls_through_after_except_star(value):  # [inconsistent-return-statements]
    if value:
        return 1
    try:
        print(value)
    except* ValueError:
        raise


def returns_in_try_body(value):
    if value:
        return 1
    try:
        return int(value)
    except* ValueError:
        raise


def returns_in_else(value):
    try:
        number = int(value)
    except* ValueError:
        raise
    else:
        return number
