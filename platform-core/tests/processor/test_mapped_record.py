import pytest

from processor.mapped_record import MappedRecord


class TestMappedRecordConstruction:
    def test_all_fields_set(self):
        record = MappedRecord(
            target_type="Block",
            source_id="abc-123",
            collected_at="2026-01-01T00:00:00+00:00",
            fields={"height": 100},
        )
        assert record.target_type == "Block"
        assert record.source_id == "abc-123"
        assert record.collected_at == "2026-01-01T00:00:00+00:00"
        assert record.fields == {"height": 100}

    def test_fields_defaults_to_empty_dict(self):
        record = MappedRecord(
            target_type="Block",
            source_id="abc-123",
            collected_at="2026-01-01T00:00:00+00:00",
        )
        assert record.fields == {}

    def test_default_fields_not_shared_across_instances(self):
        a = MappedRecord(target_type="X", source_id="1", collected_at="t")
        b = MappedRecord(target_type="X", source_id="2", collected_at="t")
        a.fields["key"] = "val"
        assert "key" not in b.fields

    def test_fields_accepts_nested_values(self):
        record = MappedRecord(
            target_type="Block",
            source_id="x",
            collected_at="t",
            fields={"meta": {"tags": ["a", "b"]}},
        )
        assert record.fields["meta"]["tags"] == ["a", "b"]

    def test_equality_by_value(self):
        a = MappedRecord("T", "id", "ts", {"k": 1})
        b = MappedRecord("T", "id", "ts", {"k": 1})
        assert a == b

    def test_inequality_on_different_fields(self):
        a = MappedRecord("T", "id", "ts", {"k": 1})
        b = MappedRecord("T", "id", "ts", {"k": 2})
        assert a != b