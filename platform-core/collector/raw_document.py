from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class RawDocument:
    """Enveloppe standard transportant une donnée brute depuis sa source.

    Le champ data est opaque — aucun module en aval ne l'interprète
    avant le processor.
    """

    id: str
    source: str
    type: str
    time: datetime
    datacontenttype: str
    data: Any

    @classmethod
    def create(
        cls,
        source: str,
        type: str,
        data: Any,
        datacontenttype: str = "application/json",
    ) -> RawDocument:
        """Construit un RawDocument avec id et time générés automatiquement."""
        return cls(
            id=str(uuid.uuid4()),
            source=source,
            type=type,
            time=datetime.now(timezone.utc),
            datacontenttype=datacontenttype,
            data=data,
        )