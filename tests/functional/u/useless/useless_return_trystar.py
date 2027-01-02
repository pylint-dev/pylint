"""Test ``useless-return`` at the end of a ``try/except*`` block."""

# pylint: disable=missing-docstring, return-in-finally, lost-exception


def return_none_in_else():  # [useless-return]
    try:
        print(1)
    except* ValueError:
        print(2)
    else:
        print(3)
        return None


def bare_return_in_finally():  # [useless-return]
    try:
        print(1)
    except* ValueError:
        print(2)
    finally:
        print(3)
        return


def return_in_try_body():
    try:
        print(1)
        return None
    except* ValueError:
        print(2)
