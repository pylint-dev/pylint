"""A ``functools.partial`` object is judged by the function that it wraps."""
# pylint: disable=missing-function-docstring,missing-class-docstring,too-few-public-methods
# pylint: disable=invalid-name,useless-return

import itertools
import math
import select
import time
from functools import partial


def show(first, second):
    print(first, second)


def show_and_return_none(first, second):
    print(first, second)
    return None


def add(first, second):
    return first + second


async def fetch(session, url):
    await session.get(url)


# Nothing is known about what functions written in C return
wait = partial(select.select, [], [], [])
READY, _, _ = wait(1)
NEXT_ID = partial(next, itertools.count())()
POWER = partial(partial(math.pow, 2), 3)()
SLEEP = partial(time.sleep, 1)()


class Counter:
    next_id = partial(next, itertools.count())
    show_one = partial(show, 1)

    def __init__(self):
        self.identifier = self.next_id()

    async def wait_for(self, url):
        await fetch(None, url)


FIRST_ID = Counter.next_id()
wait_coroutine = Counter.wait_for(Counter(), "url")
SHOWN_BY_CLASS = Counter.show_one(2)  # [assignment-from-no-return]


# Calling a partial of a coroutine function returns a coroutine
coroutine = partial(fetch, None)("url")

SUM = partial(add, 1)(2)
SHOWN = partial(show, 1)(2)  # [assignment-from-no-return]
SHOWN_TWICE = partial(partial(show, 1), 2)()  # [assignment-from-no-return]
SHOWN_NONE = partial(show_and_return_none, 1)(2)  # [assignment-from-none]
