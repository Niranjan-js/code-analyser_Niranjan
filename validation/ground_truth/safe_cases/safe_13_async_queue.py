import asyncio

async def drain(q: asyncio.Queue) -> list:
    items = []
    while not q.empty():
        items.append(await q.get())
    return items
