"""Attributes assigned on a metaclass that cannot be inferred make the
metaclass lookup of ``__aenter__`` raise ``InferenceError``. The
``not-async-context-manager`` check only caught ``NotFoundError`` and crashed.
"""

# pylint: disable=missing-docstring,undefined-variable,too-few-public-methods


class AsyncEnterMeta(type):
    __aenter__, __aexit__ = UNKNOWN_HOOKS


class WithUninferableAsyncEnter(metaclass=AsyncEnterMeta):
    pass


async def use_uninferable_async_enter():
    async with WithUninferableAsyncEnter:
        pass
