from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from ..base import AbstractAdapter
from ..raw_document import RawDocument
from ..registry import register

logger = logging.getLogger(__name__)


@register("static")
class StaticAdapter(AbstractAdapter):
    """Adaptateur fichier statique — lit un fichier JSON une seule fois et termine.

    Conçu pour les données de démo ou de test. Toujours one_shot.
    Le chemin 'path' est résolu relativement au répertoire du package
    via le champ '_package_path' injecté par build_registry().
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self._source_id: str = config["id"]
        package_path = Path(config.get("_package_path", "."))
        self._path: Path = package_path / config["path"]
        self._event_type: str = config.get("event_type", "resource.collected")

    @property
    def source_id(self) -> str:
        return self._source_id

    async def run(self, queue: asyncio.Queue[RawDocument]) -> None:
        data = json.loads(self._path.read_text(encoding="utf-8"))
        doc = RawDocument.create(
            source=self._source_id,
            type=self._event_type,
            data=data,
        )
        await queue.put(doc)
        logger.debug("%s — RawDocument poussé depuis %s", self._source_id, self._path)
