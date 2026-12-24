import asyncio


async def send_report():
    await asyncio.sleep(1)


async def main():
    asyncio.create_task(send_report())  # [asyncio-dangling-task]
