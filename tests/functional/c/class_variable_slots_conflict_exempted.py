# pylint: disable=missing-docstring,too-few-public-methods
class Example:
    __slots__ = ["field"]
    field: int


class DictAndWeakrefInSlots:
    """Python never reports a conflict for ``__dict__`` and ``__weakref__``."""

    __slots__ = ("__dict__", "__weakref__")

    @property
    def __dict__(self):
        return {}

    @property
    def __weakref__(self):
        return None
