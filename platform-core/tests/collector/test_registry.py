from __future__ import annotations

import pytest

from collector import load_adapter
from collector.adapters.file_watch import FileWatchAdapter
from collector.adapters.http import HttpAdapter
from collector import registry as reg_module
from collector.base import AbstractAdapter


def test_load_adapter_returns_http_adapter():
    config = {
        "id": "test_http",
        "type": "http",
        "url": "https://example.com",
        "event_type": "test.event",
    }
    adapter = load_adapter(config)
    assert isinstance(adapter, HttpAdapter)
    assert adapter.source_id == "test_http"


def test_load_adapter_returns_file_adapter(tmp_path):
    config = {
        "id": "test_file",
        "type": "file",
        "path": str(tmp_path),
        "event_type": "test.event",
    }
    adapter = load_adapter(config)
    assert isinstance(adapter, FileWatchAdapter)
    assert adapter.source_id == "test_file"


def test_load_adapter_unknown_type_raises():
    with pytest.raises(ValueError, match="Adaptateur inconnu"):
        load_adapter({"id": "x", "type": "does_not_exist"})


def test_load_adapter_missing_type_raises():
    with pytest.raises(ValueError, match="champ 'type' est absent"):
        load_adapter({"id": "x"})


def test_error_message_lists_available_types():
    with pytest.raises(ValueError, match="http"):
        load_adapter({"id": "x", "type": "unknown"})


def test_register_decorator_adds_to_registry(monkeypatch):
    fake_registry: dict = {}
    monkeypatch.setattr(reg_module, "_REGISTRY", fake_registry)

    import asyncio

    @reg_module.register("fake")
    class FakeAdapter(AbstractAdapter):
        @property
        def source_id(self) -> str:
            return "fake"

        async def run(self, queue: asyncio.Queue) -> None:
            pass

    assert "fake" in fake_registry
    assert fake_registry["fake"] is FakeAdapter