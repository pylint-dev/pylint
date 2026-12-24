"""Tests for asyncio-dangling-task."""
# pylint: disable=missing-function-docstring,unused-variable

import asyncio
from asyncio import create_task, ensure_future

BACKGROUND_TASKS = set()


async def job():
    await asyncio.sleep(1)


async def dangling():
    asyncio.create_task(job())  # [asyncio-dangling-task]
    asyncio.ensure_future(job())  # [asyncio-dangling-task]
    create_task(job())  # [asyncio-dangling-task]
    ensure_future(job())  # [asyncio-dangling-task]


async def stored():
    task = asyncio.create_task(job())
    BACKGROUND_TASKS.add(asyncio.create_task(job()))
    future = asyncio.ensure_future(job())
    await asyncio.create_task(job())
    tasks = [asyncio.create_task(job()) for _ in range(3)]
    return asyncio.create_task(job())


async def task_group():
    async with asyncio.TaskGroup() as group:
        group.create_task(job())
