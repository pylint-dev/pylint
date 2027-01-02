"""A name bound by a ``type`` statement (a TypeVar) is not an async context manager."""
# pylint: disable=missing-docstring

type Alias[T] = int


async def func():
    async with T:  # [not-async-context-manager]
        pass
