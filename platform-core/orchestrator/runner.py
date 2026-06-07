from __future__ import annotations

import asyncio
import logging
import signal
from pathlib import Path

from ontology import OntologyEngine, configure_neo4j

from .config import build_registry
from .consumer import consume

logger = logging.getLogger(__name__)

MOTOR_PATH = Path(__file__).parent.parent.parent / "motor.yaml"


async def _run(motor_path: Path) -> None:
    config = build_registry(motor_path)
    configure_neo4j(config.neo4j_url)

    engines: dict[Path, OntologyEngine] = {
        source.package_path: OntologyEngine(source.package_path / "schemas")
        for source in config.registry.values()
    }

    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    adapter_tasks = [
        asyncio.create_task(
            source.adapter.run(queue),
            name=f"adapter:{source_id}",
        )
        for source_id, source in config.registry.items()
    ]
    for source_id in config.registry:
        logger.info("Adaptateur démarré : %s", source_id)

    consumer_task = asyncio.create_task(
        consume(queue, config.registry, engines),
        name="consumer",
    )

    def _shutdown() -> None:
        logger.info("Signal reçu — arrêt en cours...")
        for task in adapter_tasks:
            task.cancel()
        consumer_task.cancel()

    loop.add_signal_handler(signal.SIGTERM, _shutdown)
    loop.add_signal_handler(signal.SIGINT, _shutdown)

    # Attend que tous les adaptateurs terminent (naturellement en one_shot, ou via signal)
    await asyncio.gather(*adapter_tasks, return_exceptions=True)

    # Draine les documents restants dans la queue avant d'arrêter le consumer
    await queue.join()

    consumer_task.cancel()
    await asyncio.gather(consumer_task, return_exceptions=True)

    logger.info("Arrêt propre.")


def main(motor_path: str | Path = MOTOR_PATH) -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(_run(Path(motor_path)))
