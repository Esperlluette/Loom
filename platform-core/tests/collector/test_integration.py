from __future__ import annotations

import asyncio
from datetime import datetime

import pytest

from collector.adapters.http import HttpAdapter
from collector.raw_document import RawDocument

TODO_URL = "https://jsonplaceholder.typicode.com/todos/1"
EXPECTED = {
    "userId": 1,
    "id": 1,
    "title": "delectus aut autem",
    "completed": False,
}
CONFIG = {
    "id": "jsonplaceholder_todos",
    "type": "http",
    "url": TODO_URL,
    "event_type": "todo.collected",
    "interval_seconds": 999,
}


@pytest.mark.integration
async def test_fetch_returns_raw_document():
    adapter = HttpAdapter(CONFIG)
    queue: asyncio.Queue[RawDocument] = asyncio.Queue()

    task = asyncio.create_task(adapter.run(queue))
    doc = await asyncio.wait_for(queue.get(), timeout=10.0)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)

    assert isinstance(doc, RawDocument)
    assert doc.source == "jsonplaceholder_todos"
    assert doc.type == "todo.collected"
    assert isinstance(doc.time, datetime)
    assert doc.time.tzinfo is not None
    assert doc.data == EXPECTED