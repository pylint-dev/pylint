"""``__aiter__`` and ``__anext__`` exist since Python 3.5, before ``aiter()``."""
# pylint: disable=missing-class-docstring, missing-function-docstring
# pylint: disable=too-few-public-methods


class Countdown:
    def __aiter__(self):
        return self

    async def __anext__(self):
        raise StopAsyncIteration
