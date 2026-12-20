"""Regression test for https://github.com/pylint-dev/pylint/issues/5337

A resource handed to an ``AsyncExitStack`` is managed by the stack, like for
``ExitStack`` (#4654).
"""

# pylint: disable=missing-function-docstring
import contextlib


async def enter_context_in_async_exit_stack():
    async with contextlib.AsyncExitStack() as stack:
        stack.enter_context(open("data.bin", "wb"))  # must not trigger


async def open_outside_async_exit_stack():
    async with contextlib.AsyncExitStack():
        _ = open("data.bin", "wb")  # [consider-using-with]
