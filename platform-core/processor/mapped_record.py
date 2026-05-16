from dataclasses import dataclass, field


@dataclass
class MappedRecord:
    """Output contract of any processor — a typed, flattened record ready for ontology mapping.

    Attributes:
        target_type:  Ontology node type (e.g. "Block", "Transaction").
        source_id:    UUID of the originating RawDocument.
        collected_at: ISO 8601 UTC string serialised from RawDocument.time.
        fields:       Extracted key/value pairs to be written as node properties.
    """

    target_type: str
    source_id: str
    collected_at: str
    fields: dict = field(default_factory=dict)