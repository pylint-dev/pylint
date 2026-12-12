"""A cycle between base classes must not end in a ``RecursionError``.

https://github.com/pylint-dev/pylint/issues/9190
"""

# pylint: disable=missing-docstring


def function():
    class First(Second):  # [used-before-assignment]
        pass

    class Second(First):
        pass

    return First, Second
