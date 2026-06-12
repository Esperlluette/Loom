from __future__ import annotations

import asyncio
from datetime import datetime

import pytest
from aioresponses import aioresponses

from collector.adapters.http import HttpAdapter
from collector.raw_document import RawDocument

URL = "https://example.com/api"
BASE_CONFIG = {
    "id": "test_source",
    "type": "http",
    "url": URL,
    "event_type": "test.event",
    "interval_seconds": 999,
}


async def _run_once(adapter: HttpAdapter) -> RawDocument:
    """Lance run(), attend le premier RawDocument dans la queue, annule la tâche."""
    queue: asyncio.Queue[RawDocument] = asyncio.Queue()
    task = asyncio.create_task(adapter.run(queue))
    doc = await asyncio.wait_for(queue.get(), timeout=2.0)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    return doc


async def test_run_pushes_raw_document():
    adapter = HttpAdapter(BASE_CONFIG)
    with aioresponses() as m:
        m.get(URL, payload={"key": "value"})
        doc = await _run_once(adapter)

    assert isinstance(doc, RawDocument)
    assert doc.source == "test_source"
    assert doc.type == "test.event"
    assert doc.data == {"key": "value"}
    assert doc.datacontenttype == "application/json"
    assert isinstance(doc.time, datetime)


async def test_run_continues_after_http_error():
    config = {**BASE_CONFIG, "interval_seconds": 0.01}
    adapter = HttpAdapter(config)

    with aioresponses() as m:
        m.get(URL, status=500)
        m.get(URL, payload={"recovered": True})
        doc = await _run_once(adapter)

    assert doc.data == {"recovered": True}


async def test_cancelled_error_propagates():
    adapter = HttpAdapter(BASE_CONFIG)
    queue: asyncio.Queue[RawDocument] = asyncio.Queue()

    with aioresponses() as m:
        m.get(URL, payload={})
        task = asyncio.create_task(adapter.run(queue))
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


async def test_source_id_from_config():
    adapter = HttpAdapter({**BASE_CONFIG, "id": "my_custom_id"})
    assert adapter.source_id == "my_custom_id"


async def test_custom_event_type():
    adapter = HttpAdapter({**BASE_CONFIG, "event_type": "custom.event"})
    with aioresponses() as m:
        m.get(URL, payload={})
        doc = await _run_once(adapter)

    assert doc.type == "custom.event"


async def test_html_content_type_is_fetched_as_text():
    config = {**BASE_CONFIG, "content_type": "text/html"}
    adapter = HttpAdapter(config)
    html = "<div class='quote'><small class='author'>Einstein</small></div>"

    with aioresponses() as m:
        m.get(URL, body=html, content_type="text/html")
        doc = await _run_once(adapter)

    assert doc.data == html              # pas de response.json() sur du HTML
    assert isinstance(doc.data, str)
    assert doc.datacontenttype == "text/html"