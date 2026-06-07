from __future__ import annotations

import logging
from pathlib import Path

import yaml
from neomodel import db

from processor.mapped_record import MappedRecord

logger = logging.getLogger(__name__)


class OntologyEngine:
    def __init__(self, schemas_path: Path) -> None:
        self._schemas: dict[str, dict] = {}
        for yaml_file in sorted(schemas_path.glob("*.yaml")):
            with open(yaml_file) as f:
                schema = yaml.safe_load(f)
            self._schemas[schema["type"]] = schema
        logger.info("OntologyEngine: %d schéma(s) chargé(s) depuis %s", len(self._schemas), schemas_path)

    def write(self, record: MappedRecord) -> None:
        schema = self._schemas.get(record.target_type)
        if schema is None:
            logger.warning("Type inconnu : %s — record ignoré", record.target_type)
            return

        unique_key = schema["unique_key"]
        key_value = record.fields.get(unique_key)
        if key_value is None:
            logger.warning("Clé unique '%s' absente — record ignoré", unique_key)
            return

        props = dict(record.fields)
        props["_collected_at"] = record.collected_at
        props["_source_id"] = record.source_id

        label = record.target_type
        query = (
            f"MERGE (n:{label} {{{unique_key}: $key_value}}) "
            "SET n += $props"
        )
        db.cypher_query(query, {"key_value": key_value, "props": props})
        logger.debug("Nœud écrit : %s(%s=%s)", label, unique_key, key_value)

    def resolve_links(self, record: MappedRecord) -> None:
        schema = self._schemas.get(record.target_type)
        if schema is None:
            return

        for link in schema.get("links", []):
            try:
                self._resolve_link(record, link)
            except Exception as exc:
                logger.warning("Lien non résolu (%s) : %s", link.get("type"), exc)

    def _resolve_link(self, record: MappedRecord, link: dict) -> None:
        strategy = link.get("strategy", "match_single")
        source_field = link["source_field"]
        rel_type = link["type"]
        target_label = link["target"]
        target_key = link["target_key"]

        source_label = record.target_type
        source_unique_key = self._schemas[source_label]["unique_key"]
        source_val = record.fields.get(source_unique_key)
        if source_val is None:
            return

        if strategy == "match_list":
            targets = record.fields.get(source_field) or []
            for target_val in targets:
                self._merge_rel(source_label, source_unique_key, source_val,
                                rel_type, target_label, target_key, target_val)
        else:
            target_val = record.fields.get(source_field)
            if target_val is None:
                return
            self._merge_rel(source_label, source_unique_key, source_val,
                            rel_type, target_label, target_key, target_val)

    def _merge_rel(
        self,
        source_label: str, source_key: str, source_val,
        rel_type: str,
        target_label: str, target_key: str, target_val,
    ) -> None:
        # MERGE on target creates a stub node if it doesn't exist yet,
        # allowing relationships to be declared before the target source is ingested.
        query = (
            f"MATCH (a:{source_label} {{{source_key}: $src}}) "
            f"MERGE (b:{target_label} {{{target_key}: $tgt}}) "
            f"MERGE (a)-[:{rel_type}]->(b)"
        )
        db.cypher_query(query, {"src": source_val, "tgt": target_val})
        logger.debug("Relation créée : %s -[%s]-> %s", source_label, rel_type, target_label)
