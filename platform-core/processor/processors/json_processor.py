from __future__ import annotations

from typing import TYPE_CHECKING, Any

import jmespath

from processor.base import AbstractProcessor
from processor.mapped_record import MappedRecord
from processor.registry import register

if TYPE_CHECKING:
    from collector.raw_document import RawDocument


@register("json")
class JsonProcessor(AbstractProcessor):
    """Maps a RawDocument whose data is a JSON-compatible structure.

    Mapping dict shape::

        target_type: Block
        iterate: "transactions"   # JMESPath to a list; omit or empty for single-object mode
        maps:
          - from: "height"        # JMESPath applied to each item (or to data directly)
            to:   "height"        # key written into MappedRecord.fields

    In single-object mode (no iterate), data itself is the mapped item.
    In list mode, each element of the resolved list produces one MappedRecord.
    Fields whose JMESPath resolves to None are silently omitted.
    """

    def process(self, doc: "RawDocument", mapping: dict) -> list[MappedRecord]:
        target_type: str = mapping["target_type"]
        rules: list[dict] = mapping.get("maps", [])
        iterate: str | None = mapping.get("iterate") or None

        if iterate:
            items: list[Any] = jmespath.search(iterate, doc.data) or []
        else:
            items = [doc.data]

        return [self._map_item(item, target_type, rules, doc) for item in items]

    def _map_item(
        self,
        data: Any,
        target_type: str,
        rules: list[dict],
        doc: "RawDocument",
    ) -> MappedRecord:
        fields: dict[str, Any] = {}
        for rule in rules:
            value = jmespath.search(rule["from"], data)
            if value is not None:
                fields[rule["to"]] = value

        return MappedRecord(
            target_type=target_type,
            source_id=doc.id,
            collected_at=doc.time.isoformat(),  # fix : était doc.time (datetime) dans le MVP
            fields=fields,
        )