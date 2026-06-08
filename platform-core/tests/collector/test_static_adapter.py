import asyncio

from collector.adapters.static import StaticAdapter


async def test_json_content_type_is_deserialised_to_dict(tmp_path):
    (tmp_path / "data.json").write_text('{"a": 1, "b": [2, 3]}', encoding="utf-8")
    adapter = StaticAdapter(
        {"id": "s", "path": "data.json", "_package_path": str(tmp_path)}
    )
    queue: asyncio.Queue = asyncio.Queue()
    await adapter.run(queue)

    doc = queue.get_nowait()
    assert doc.data == {"a": 1, "b": [2, 3]}
    assert doc.datacontenttype == "application/json"


async def test_html_content_type_is_pushed_as_raw_string(tmp_path):
    html = "<ul><li class='skill'>Python</li></ul>"
    (tmp_path / "page.html").write_text(html, encoding="utf-8")
    adapter = StaticAdapter(
        {
            "id": "s",
            "path": "page.html",
            "content_type": "text/html",
            "_package_path": str(tmp_path),
        }
    )
    queue: asyncio.Queue = asyncio.Queue()
    await adapter.run(queue)

    doc = queue.get_nowait()
    assert doc.data == html          # pas de json.loads sur du HTML
    assert isinstance(doc.data, str)
    assert doc.datacontenttype == "text/html"
