from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from collector import RawDocument
from ontology import OntologyEngine
from processor import load_mapping, load_processor

from .config import SourceConfig

logger = logging.getLogger(__name__)


async def consume(
    queue: asyncio.Queue[RawDocument],
    registry: dict[str, SourceConfig],
    engines: dict[Path, OntologyEngine],
) -> None:
    """Coroutine consumer — lit la queue et route vers processor puis ontology.

    Tourne indéfiniment. Les erreurs par document sont loggées et ignorées
    pour ne pas bloquer la queue. asyncio.CancelledError est toujours reraisé.
    """
    mapping_cache: dict[Path, dict] = {}

    while True:
        try:
            doc = await queue.get()
            _handle(doc, registry, engines, mapping_cache)
            queue.task_done()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error("Erreur consumer sur %s : %s", doc.source, exc)


def _handle(
    doc: RawDocument,
    registry: dict[str, SourceConfig],
    engines: dict[Path, OntologyEngine],
    mapping_cache: dict[Path, dict],
) -> None:
    """Traite un RawDocument : extraction → écriture nœuds → résolution liens."""
    config = registry.get(doc.source)
    if config is None:
        logger.warning("Source inconnue : %s — document ignoré", doc.source)
        return

    engine = engines.get(config.package_path)
    if engine is None:
        logger.warning("Pas d'OntologyEngine pour le package %s — document ignoré", config.package_path)
        return

    try:
        processor = load_processor(config.processor_type)
    except KeyError:
        logger.warning("Processor inconnu : %s — document ignoré", config.processor_type)
        return

    if config.mapping_path not in mapping_cache:
        mapping_cache[config.mapping_path] = load_mapping(config.mapping_path)
    mapping = mapping_cache[config.mapping_path]

    records = processor.process(doc, mapping)

    for record in records:
        engine.write(record)

    for record in records:
        engine.resolve_links(record)

    logger.debug("%s — %d record(s) traité(s)", doc.source, len(records))
