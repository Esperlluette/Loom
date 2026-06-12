from __future__ import annotations

from pathlib import Path
from unittest.mock import call, patch

import pytest
import yaml

from ontology.engine import OntologyEngine
from processor.mapped_record import MappedRecord


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_schema(directory: Path, schema: dict) -> None:
    path = directory / f"{schema['type'].lower()}.yaml"
    path.write_text(yaml.dump(schema))


def _story_schema() -> dict:
    return {
        "type": "Story",
        "unique_key": "object_id",
        "fields": {
            "object_id": {"type": "string"},
            "title": {"type": "string"},
            "points": {"type": "integer"},
        },
    }


def _record(fields: dict | None = None) -> MappedRecord:
    return MappedRecord(
        target_type="Story",
        source_id="uuid-001",
        collected_at="2026-01-01T00:00:00+00:00",
        fields=fields or {"object_id": "42", "title": "Hello HN", "points": 100},
    )


# ---------------------------------------------------------------------------
# Schema loading
# ---------------------------------------------------------------------------

class TestSchemaLoading:
    def test_loads_schema_from_yaml(self, tmp_path):
        _write_schema(tmp_path, _story_schema())
        engine = OntologyEngine(tmp_path)
        assert "Story" in engine._schemas

    def test_multiple_schemas_loaded(self, tmp_path):
        _write_schema(tmp_path, _story_schema())
        _write_schema(tmp_path, {"type": "User", "unique_key": "username", "fields": {}})
        engine = OntologyEngine(tmp_path)
        assert len(engine._schemas) == 2

    def test_empty_directory_loads_no_schemas(self, tmp_path):
        engine = OntologyEngine(tmp_path)
        assert engine._schemas == {}


# ---------------------------------------------------------------------------
# write()
# ---------------------------------------------------------------------------

class TestWrite:
    @patch("ontology.engine.db")
    def test_write_calls_cypher_merge(self, mock_db, tmp_path):
        _write_schema(tmp_path, _story_schema())
        engine = OntologyEngine(tmp_path)
        engine.write(_record())

        mock_db.cypher_query.assert_called_once()
        query, params = mock_db.cypher_query.call_args[0]
        assert "MERGE" in query
        assert "Story" in query
        assert params["key_value"] == "42"

    @patch("ontology.engine.db")
    def test_write_sets_collected_at_and_source_id(self, mock_db, tmp_path):
        _write_schema(tmp_path, _story_schema())
        engine = OntologyEngine(tmp_path)
        rec = _record()
        engine.write(rec)

        _, params = mock_db.cypher_query.call_args[0]
        assert params["props"]["_collected_at"] == rec.collected_at
        assert params["props"]["_source_id"] == rec.source_id

    @patch("ontology.engine.db")
    def test_write_unknown_type_is_ignored(self, mock_db, tmp_path):
        engine = OntologyEngine(tmp_path)
        rec = MappedRecord(target_type="Ghost", source_id="x", collected_at="t", fields={"id": "1"})
        engine.write(rec)
        mock_db.cypher_query.assert_not_called()

    @patch("ontology.engine.db")
    def test_write_missing_unique_key_is_ignored(self, mock_db, tmp_path):
        _write_schema(tmp_path, _story_schema())
        engine = OntologyEngine(tmp_path)
        rec = MappedRecord(target_type="Story", source_id="x", collected_at="t", fields={"title": "no id"})
        engine.write(rec)
        mock_db.cypher_query.assert_not_called()


# ---------------------------------------------------------------------------
# resolve_links()
# ---------------------------------------------------------------------------

class TestResolveLinks:
    def _schema_with_link(self, strategy: str = "match_single") -> dict:
        return {
            "type": "Story",
            "unique_key": "object_id",
            "fields": {"object_id": {"type": "string"}},
            "links": [
                {
                    "type": "POSTED_BY",
                    "target": "User",
                    "target_key": "username",
                    "source_field": "author",
                    "strategy": strategy,
                }
            ],
        }

    @patch("ontology.engine.db")
    def test_resolve_match_single_creates_rel(self, mock_db, tmp_path):
        _write_schema(tmp_path, self._schema_with_link("match_single"))
        engine = OntologyEngine(tmp_path)
        rec = MappedRecord(
            target_type="Story",
            source_id="x",
            collected_at="t",
            fields={"object_id": "42", "author": "pg"},
        )
        engine.resolve_links(rec)

        mock_db.cypher_query.assert_called_once()
        query, params = mock_db.cypher_query.call_args[0]
        assert "MERGE" in query
        assert "POSTED_BY" in query
        assert params["src"] == "42"
        assert params["tgt"] == "pg"

    @patch("ontology.engine.db")
    def test_resolve_match_list_creates_one_rel_per_item(self, mock_db, tmp_path):
        _write_schema(tmp_path, self._schema_with_link("match_list"))
        engine = OntologyEngine(tmp_path)
        rec = MappedRecord(
            target_type="Story",
            source_id="x",
            collected_at="t",
            fields={"object_id": "42", "author": ["pg", "dang"]},
        )
        engine.resolve_links(rec)

        assert mock_db.cypher_query.call_count == 2

    @patch("ontology.engine.db")
    def test_resolve_missing_source_field_skips(self, mock_db, tmp_path):
        _write_schema(tmp_path, self._schema_with_link("match_single"))
        engine = OntologyEngine(tmp_path)
        rec = MappedRecord(
            target_type="Story",
            source_id="x",
            collected_at="t",
            fields={"object_id": "42"},
        )
        engine.resolve_links(rec)
        mock_db.cypher_query.assert_not_called()

    @patch("ontology.engine.db")
    def test_resolve_empty_list_skips(self, mock_db, tmp_path):
        _write_schema(tmp_path, self._schema_with_link("match_list"))
        engine = OntologyEngine(tmp_path)
        rec = MappedRecord(
            target_type="Story",
            source_id="x",
            collected_at="t",
            fields={"object_id": "42", "author": []},
        )
        engine.resolve_links(rec)
        mock_db.cypher_query.assert_not_called()

    @patch("ontology.engine.db")
    def test_resolve_no_links_in_schema_is_noop(self, mock_db, tmp_path):
        _write_schema(tmp_path, _story_schema())
        engine = OntologyEngine(tmp_path)
        engine.resolve_links(_record())
        mock_db.cypher_query.assert_not_called()

    @patch("ontology.engine.db")
    def test_resolve_unknown_type_is_noop(self, mock_db, tmp_path):
        engine = OntologyEngine(tmp_path)
        rec = MappedRecord(target_type="Ghost", source_id="x", collected_at="t", fields={})
        engine.resolve_links(rec)
        mock_db.cypher_query.assert_not_called()
