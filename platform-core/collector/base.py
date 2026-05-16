from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod

from .raw_document import RawDocument


class AbstractAdapter(ABC):
    """Contrat commun à tous les adaptateurs de collecte.

    Un adaptateur est une coroutine qui tourne indéfiniment et pousse
    des RawDocuments dans la queue fournie par l'orchestrateur.

    La cancellation est gérée via asyncio.CancelledError —
    l'orchestrateur annule la tâche, l'adaptateur n'implémente
    pas de mécanisme d'arrêt propre.
    """

    @property
    @abstractmethod
    def source_id(self) -> str:
        """Identifiant unique de la source, tel que déclaré dans le YAML."""

    @abstractmethod
    async def run(self, queue: asyncio.Queue[RawDocument]) -> None:
        """Boucle principale de collecte.

        Tourne indéfiniment jusqu'à cancellation.
        Chaque donnée collectée est poussée dans queue sous forme de RawDocument.
        """