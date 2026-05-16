import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from processor.processors.json_processor import JsonProcessor
from processor.mapped_record import MappedRecord


def _make_doc(data, source="test", doc_type="json") -> MagicMock:
    """Build a minimal RawDocument stand-in for processor tests.

    Using a MagicMock avoids coupling processor tests to the collector package.
    The processor only reads .id, .time, and .data from a RawDocument.
    """
    doc = MagicMock()
    doc.id = "test-uuid-0001"
    doc.time = datetime(2026, 5, 16, 12, 0, 0, tzinfo=timezone.utc)
    doc.data = data
    doc.source = source
    doc.type = doc_type
    return doc


class TestJsonProcessorSingleObject:
    def setup_method(self):
        self.processor = JsonProcessor()

    def test_basic_field_mapping(self):
        doc = _make_doc({"height": 840, "hash": "deadbeef"})
        mapping = {
            "target_type": "Block",
            "maps": [
                {"from": "height", "to": "height"},
                {"from": "hash", "to": "hash"},
            ],
        }
        records = self.processor.process(doc, mapping)
        assert len(records) == 1
        assert records[0].target_type == "Block"
        assert records[0].fields == {"height": 840, "hash": "deadbeef"}

    def test_collected_at_is_iso_string_not_datetime(self):
        doc = _make_doc({"x": 1})
        mapping = {"target_type": "Block", "maps": [{"from": "x", "to": "x"}]}
        records = self.processor.process(doc, mapping)
        assert isinstance(records[0].collected_at, str)
        assert records[0].collected_at == doc.time.isoformat()

    def test_source_id_matches_doc_id(self):
        doc = _make_doc({"x": 1})
        mapping = {"target_type": "Block", "maps": []}
        records = self.processor.process(doc, mapping)
        assert records[0].source_id == "test-uuid-0001"

    def test_missing_jmespath_field_is_omitted(self):
        doc = _make_doc({"height": 840})
        mapping = {
            "target_type": "Block",
            "maps": [
                {"from": "height", "to": "height"},
                {"from": "nonexistent", "to": "other"},
            ],
        }
        records = self.processor.process(doc, mapping)
        assert "other" not in records[0].fields
        assert records[0].fields == {"height": 840}

    def test_empty_maps_produces_empty_fields(self):
        doc = _make_doc({"height": 840})
        mapping = {"target_type": "Block", "maps": []}
        records = self.processor.process(doc, mapping)
        assert records[0].fields == {}

    def test_no_iterate_key_produces_single_record(self):
        doc = _make_doc({"x": 1})
        mapping = {"target_type": "T", "maps": [{"from": "x", "to": "x"}]}
        records = self.processor.process(doc, mapping)
        assert len(records) == 1

    def test_returns_list_of_mapped_records(self):
        doc = _make_doc({"x": 1})
        mapping = {"target_type": "T", "maps": []}
        records = self.processor.process(doc, mapping)
        assert all(isinstance(r, MappedRecord) for r in records)

    def test_nested_jmespath_from_expression(self):
        doc = _make_doc({"block": {"header": {"height": 100}}})
        mapping = {
            "target_type": "Block",
            "maps": [{"from": "block.header.height", "to": "height"}],
        }
        records = self.processor.process(doc, mapping)
        assert records[0].fields["height"] == 100


class TestJsonProcessorIterate:
    def setup_method(self):
        self.processor = JsonProcessor()

    def test_iterate_produces_one_record_per_item(self):
        doc = _make_doc({"txs": [{"value": 1}, {"value": 2}, {"value": 3}]})
        mapping = {
            "target_type": "Transaction",
            "iterate": "txs",
            "maps": [{"from": "value", "to": "value"}],
        }
        records = self.processor.process(doc, mapping)
        assert len(records) == 3
        assert [r.fields["value"] for r in records] == [1, 2, 3]

    def test_all_records_share_source_id(self):
        doc = _make_doc({"txs": [{"v": 1}, {"v": 2}]})
        mapping = {"target_type": "Tx", "iterate": "txs", "maps": []}
        records = self.processor.process(doc, mapping)
        assert all(r.source_id == doc.id for r in records)

    def test_iterate_empty_list_returns_no_records(self):
        doc = _make_doc({"txs": []})
        mapping = {"target_type": "Tx", "iterate": "txs", "maps": []}
        records = self.processor.process(doc, mapping)
        assert records == []

    def test_iterate_missing_path_returns_no_records(self):
        doc = _make_doc({})
        mapping = {"target_type": "Tx", "iterate": "txs", "maps": []}
        records = self.processor.process(doc, mapping)
        assert records == []

    def test_empty_string_iterate_treated_as_single_object(self):
        doc = _make_doc({"x": 1})
        mapping = {"target_type": "T", "iterate": "", "maps": [{"from": "x", "to": "x"}]}
        records = self.processor.process(doc, mapping)
        assert len(records) == 1

    def test_iterate_nested_jmespath_path(self):
        doc = _make_doc({"block": {"txs": [{"id": "a"}, {"id": "b"}]}})
        mapping = {
            "target_type": "Tx",
            "iterate": "block.txs",
            "maps": [{"from": "id", "to": "tx_id"}],
        }
        records = self.processor.process(doc, mapping)
        assert len(records) == 2
        assert records[0].fields["tx_id"] == "a"
        assert records[1].fields["tx_id"] == "b"

    def test_iterate_field_extraction_per_item(self):
        doc = _make_doc({"inputs": [{"addr": "X", "amt": 10}, {"addr": "Y", "amt": 20}]})
        mapping = {
            "target_type": "Input",
            "iterate": "inputs",
            "maps": [
                {"from": "addr", "to": "address"},
                {"from": "amt", "to": "amount"},
            ],
        }
        records = self.processor.process(doc, mapping)
        assert records[0].fields == {"address": "X", "amount": 10}
        assert records[1].fields == {"address": "Y", "amount": 20}


class TestJsonProcessorRegistry:
    def test_registered_under_json_key(self):
        from processor.registry import _REGISTRY
        assert "json" in _REGISTRY

    def test_registry_maps_to_json_processor_class(self):
        from processor.registry import _REGISTRY
        assert _REGISTRY["json"] is JsonProcessor

    def test_load_processor_returns_json_processor_instance(self):
        from processor.registry import load_processor
        processor = load_processor("json")
        assert isinstance(processor, JsonProcessor)

    def test_load_processor_unknown_name_raises_key_error(self):
        from processor.registry import load_processor
        with pytest.raises(KeyError, match="unknown_format"):
            load_processor("unknown_format")