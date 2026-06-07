from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from ..base import AbstractAdapter
from ..raw_document import RawDocument
from ..registry import register

logger = logging.getLogger(__name__)


@register("http")
class HttpAdapter(AbstractAdapter):
    """Adaptateur HTTP polling — interroge une URL JSON à intervalle fixe.

    La session aiohttp est créée une fois pour toute la durée de run()
    et non par requête.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self._source_id: str = config["id"]
        self._url: str = config["url"]
        self._event_type: str = config.get("event_type", "resource.collected")
        self._content_type: str = config.get("content_type", "application/json")
        self._interval: float = float(config.get("interval_seconds", 60.0))
        self._one_shot: bool = bool(config.get("one_shot", False))

    @property
    def source_id(self) -> str:
        return self._source_id

    async def run(self, queue: asyncio.Queue[RawDocument]) -> None:
        """Boucle de polling infinie.

        Une requête par intervalle. Les erreurs réseau et HTTP sont
        loggées puis ignorées — l'adaptateur continue de tourner.
        asyncio.CancelledError est toujours reraisé.
        """
        async with aiohttp.ClientSession() as session:
            while True:
                try:
                    await self._fetch_and_push(session, queue)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.warning("%s — erreur ignorée : %s", self._source_id, exc)
                if self._one_shot:
                    return
                await asyncio.sleep(self._interval)

    async def _fetch_and_push(
        self,
        session: aiohttp.ClientSession,
        queue: asyncio.Queue[RawDocument],
    ) -> None:
        """Exécute une requête et pousse le résultat dans la queue."""
        async with session.get(
            self._url,
            timeout=aiohttp.ClientTimeout(total=10),
        ) as response:
            response.raise_for_status()
            data = await response.json()

        doc = RawDocument.create(
            source=self._source_id,
            type=self._event_type,
            data=data,
            datacontenttype=self._content_type,
        )
        await queue.put(doc)
        logger.debug("%s — RawDocument poussé (%s)", self._source_id, doc.id)