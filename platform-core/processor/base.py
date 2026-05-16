from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from processor.mapped_record import MappedRecord

if TYPE_CHECKING:
    from collector.raw_document import RawDocument


class AbstractProcessor(ABC):
    """Contract every processor must fulfil.

    A processor transforms a single RawDocument into zero or more MappedRecords
    using a declarative mapping dict (loaded from YAML by the orchestrator).

    A processor does not:
    - fetch data from any source;
    - know about Neo4j or the ontology schema;
    - decide which mapping to apply (that is the orchestrator's responsibility).
    """

    @abstractmethod
    def process(self, doc: "RawDocument", mapping: dict) -> list[MappedRecord]:
        """Transform doc into MappedRecords according to mapping.

        Args:
            doc:     RawDocument emitted by a collector adapter.
            mapping: Declarative mapping dict — keys: target_type, maps, iterate (optional).

        Returns:
            A (possibly empty) list of MappedRecord instances derived from doc.
        """