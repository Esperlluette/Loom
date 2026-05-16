from __future__ import annotations

import asyncio
import logging
import signal
from pathlib import Path

from ontology import OntologyEngine, configure_neo4j

from .config import build_registry
from .consumer import consume

logger = logging.getLogger(__name__)

MOTOR_PATH = Path(__file__).parent.parent / "motor.yaml"


async def _run(motor_path: Path) -> None:
    config = build_registry(motor_path)
    configure_neo4j(config.neo4j_url)

    engines: dict[Path, OntologyEngine] = {
        source.package_path: OntologyEngine(source.package_path / "schemas")
        for source in config.registry.values()
    }

    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()
    tasks: list[asyncio.Task] = []

    for source_id, source in config.registry.items():
        tasks.append(
            asyncio.create_task(
                source.adapter.run(queue),
                name=f"adapter:{source_id}",
            )
        )
        logger.info("Adaptateur démarré : %s", source_id)

    tasks.append(
        asyncio.create_task(
            consume(queue, config.registry, engines),
            name="consumer",
        )
    )

    def _shutdown() -> None:
        logger.info("Signal reçu — arrêt en cours...")
        for task in tasks:
            task.cancel()

    loop.add_signal_handler(signal.SIGTERM, _shutdown)
    loop.add_signal_handler(signal.SIGINT, _shutdown)

    await asyncio.gather(*tasks, return_exceptions=True)

    remaining = queue.qsize()
    if remaining:
        logger.warning("%d document(s) non traité(s) à l'arrêt.", remaining)
    logger.info("Arrêt propre.")


def main(motor_path: str | Path = MOTOR_PATH) -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(_run(Path(motor_path)))