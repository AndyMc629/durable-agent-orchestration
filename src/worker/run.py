"""The demo worker. Builds itself entirely from DEMO_REGISTRY.

Adding a new demo package under src/demos/ requires no changes here.
"""

from __future__ import annotations

import asyncio
import logging

from temporalio.worker import Worker

from src.common.client import connect
from src.config import get_settings
from src.demos import DEMO_REGISTRY

logger = logging.getLogger(__name__)


async def main() -> None:
    settings = get_settings()
    # Fail fast: the provider key is needed by the invoke_model activity.
    settings.export_provider_key()

    client = await connect(settings)
    worker = Worker(
        client,
        task_queue=settings.task_queue,
        workflows=[demo.workflow for demo in DEMO_REGISTRY.values()],
        activities=[activity for demo in DEMO_REGISTRY.values() for activity in demo.activities],
    )
    logger.info(
        "Worker started: task_queue=%s provider=%s model=%s demos=%s",
        settings.task_queue,
        settings.provider,
        settings.model_name,
        sorted(DEMO_REGISTRY),
    )
    await worker.run()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    asyncio.run(main())
