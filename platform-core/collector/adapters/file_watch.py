from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from watchfiles import awatch

from ..base import AbstractAdapter
from ..raw_document import RawDocument
from ..registry import register

logger = logging.getLogger(__name__)


@register("file")
class FileWatchAdapter(AbstractAdapter):
    """Adaptateur surveillance de fichier — pousse un RawDocument à chaque modification.

    Supporte application/json (désérialisé en dict) et text/* (lu comme str).
    Le champ 'path' peut pointer vers un fichier ou un répertoire.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self._source_id: str = config["id"]
        self._path: Path = Path(config["path"])
        self._event_type: str = config.get("event_type", "resource.collected")
        self._content_type: str = config.get("content_type", "application/json")

    @property
    def source_id(self) -> str:
        return self._source_id

    async def run(self, queue: asyncio.Queue[RawDocument]) -> None:
        """Boucle de surveillance infinie via watchfiles.

        Chaque modification détectée déclenche une lecture et un push.
        Les erreurs de lecture sont loggées puis ignorées.
        asyncio.CancelledError est toujours reraisé.
        """
        async for _ in awatch(self._path):
            try:
                data = self._read()
                doc = RawDocument.create(
                    source=self._source_id,
                    type=self._event_type,
                    data=data,
                    datacontenttype=self._content_type,
                )
                await queue.put(doc)
                logger.debug("%s — RawDocument poussé (%s)", self._source_id, doc.id)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("%s — erreur ignorée : %s", self._source_id, exc)

    def _read(self) -> Any:
        """Lit le fichier surveillé et désérialise selon content_type."""
        content = self._path.read_text(encoding="utf-8")
        if self._content_type == "application/json":
            return json.loads(content)
        return content