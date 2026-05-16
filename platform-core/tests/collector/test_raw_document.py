from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import datetime, timezone

import pytest

from collector.raw_document import RawDocument


def test_create_generates_id_and_time():
    doc = RawDocument.create(source="src", type="evt", data={})
    assert doc.id
    assert isinstance(doc.time, datetime)
    assert doc.time.tzinfo == timezone.utc


def test_create_sets_fields_correctly():
    doc = RawDocument.create(
        source="my_source",
        type="my.event",
        data={"key": "value"},
        datacontenttype="application/json",
    )
    assert doc.source == "my_source"
    assert doc.type == "my.event"
    assert doc.data == {"key": "value"}
    assert doc.datacontenttype == "application/json"


def test_create_default_content_type():
    doc = RawDocument.create(source="src", type="evt", data={})
    assert doc.datacontenttype == "application/json"


def test_create_unique_ids():
    doc_a = RawDocument.create(source="src", type="evt", data={})
    doc_b = RawDocument.create(source="src", type="evt", data={})
    assert doc_a.id != doc_b.id


def test_frozen_rejects_mutation():
    doc = RawDocument.create(source="src", type="evt", data={})
    with pytest.raises(FrozenInstanceError):
        doc.source = "other"


def test_data_accepts_any_type():
    assert RawDocument.create(source="s", type="e", data={"k": "v"}).data == {"k": "v"}
    assert RawDocument.create(source="s", type="e", data=b"raw bytes").data == b"raw bytes"
    assert RawDocument.create(source="s", type="e", data="plain text").data == "plain text"
    assert RawDocument.create(source="s", type="e", data=[1, 2, 3]).data == [1, 2, 3]