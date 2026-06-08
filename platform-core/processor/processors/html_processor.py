from __future__ import annotations

from typing import TYPE_CHECKING, Any

from bs4 import BeautifulSoup

from processor.base import AbstractProcessor
from processor.mapped_record import MappedRecord
from processor.registry import register

if TYPE_CHECKING:
    from collector.raw_document import RawDocument

# html.parser (stdlib) : zéro dépendance binaire, tolérant au HTML malformé.
# Surchargeable par mapping["parser"] (ex. "lxml" si la lib est installée).
_DEFAULT_PARSER = "html.parser"


@register("html")
class HtmlProcessor(AbstractProcessor):
    """Maps a RawDocument whose data is an HTML string, via CSS selectors.

    Mapping dict shape::

        target_type: Company
        iterate: "li.result-card"   # CSS selector → one MappedRecord per match
        parser: "html.parser"       # optional, defaults to stdlib html.parser
        maps:
          - from: "span.company"    # CSS selector relative to the iterated item
            to:   company           # key written into MappedRecord.fields
          - from: "a.offer-link"
            attr: href              # extract an attribute instead of text
            to:   url
          - from: "ul.skills li"
            to:   technologies
            all:  true              # collect ALL matches into a list (multi-value)

    Single-object mode (no iterate): the whole document is the item.
    Text mode (no attr): element.get_text(strip=True). Attribute mode: element[attr].

    Robustness contract — this processor never raises on input data:
    malformed/empty HTML or a non-string payload yields [] (or empty fields),
    so a failing document cannot wedge the consumer's queue.join().
    Mapping errors (missing 'from'/'to') do surface, exactly like JsonProcessor.
    """

    def process(self, doc: "RawDocument", mapping: dict) -> list[MappedRecord]:
        data = doc.data
        if not isinstance(data, (str, bytes)):
            return []

        try:
            soup = BeautifulSoup(data, mapping.get("parser", _DEFAULT_PARSER))
        except Exception:
            return []

        target_type: str = mapping["target_type"]
        rules: list[dict] = mapping.get("maps", [])
        iterate: str | None = mapping.get("iterate") or None

        items = soup.select(iterate) if iterate else [soup]
        return [self._map_item(item, target_type, rules, doc) for item in items]

    def _map_item(
        self,
        element: Any,
        target_type: str,
        rules: list[dict],
        doc: "RawDocument",
    ) -> MappedRecord:
        fields: dict[str, Any] = {}
        for rule in rules:
            value = self._extract(element, rule)
            if value is not None:
                fields[rule["to"]] = value

        return MappedRecord(
            target_type=target_type,
            source_id=doc.id,
            collected_at=doc.time.isoformat(),
            fields=fields,
        )

    def _extract(self, element: Any, rule: dict) -> Any:
        selector: str = rule["from"]
        attr: str | None = rule.get("attr")

        # Multi-value mode: ALWAYS return a list (possibly empty) so the
        # ontology's match_list strategy never iterates over a bare string.
        if rule.get("all"):
            values = [self._value_of(node, attr) for node in element.select(selector)]
            return [v for v in values if v]

        node = element.select_one(selector)
        if node is None:
            return None
        return self._value_of(node, attr)

    @staticmethod
    def _value_of(node: Any, attr: str | None) -> Any:
        if attr:
            return node.get(attr)
        return node.get_text(strip=True)
