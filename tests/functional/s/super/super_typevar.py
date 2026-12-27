"""A name bound by a ``type`` statement (a TypeVar) is a bad super() argument."""
# pylint: disable=missing-docstring,too-few-public-methods

type Alias[T] = int


class Example:
    def __init__(self):
        super(T, self).__init__()  # [bad-super-call]
