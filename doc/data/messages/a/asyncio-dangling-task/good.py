import asyncio

BACKGROUND_TASKS = set()


async def send_report():
    await asyncio.sleep(1)


async def main():
    task = asyncio.create_task(send_report())
    BACKGROUND_TASKS.add(task)
    task.add_done_callback(BACKGROUND_TASKS.discard)
