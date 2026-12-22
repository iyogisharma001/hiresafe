"""Runs the job worker inside the API process (RUN_WORKER_IN_API=true)."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from procrastinate.exceptions import AlreadyEnqueued

from app.jobs.app import app
from app.jobs.tasks import recover_stuck_checks, retention

logger = logging.getLogger(__name__)

RESTART_DELAY_S = 5.0


async def queue_startup_maintenance() -> None:
    """Run both maintenance tasks once now, so a restart or a long sleep never delays them."""
    for task in (retention, recover_stuck_checks):
        # AlreadyEnqueued: another process queued it a moment ago.
        with suppress(AlreadyEnqueued):
            await task.configure(queueing_lock=f"startup-{task.name}").defer_async(timestamp=0)


async def run_worker_forever() -> None:
    """The worker, including its periodic tasks. Starts again if it crashes."""
    while True:
        try:
            await app.run_worker_async(
                name="api", install_signal_handlers=False, shutdown_graceful_timeout=10
            )
        except Exception as exc:
            # Type only: the message could hold connection details.
            logger.error("Worker stopped: %s. Restarting.", type(exc).__name__)
        await asyncio.sleep(RESTART_DELAY_S)


@asynccontextmanager
async def worker_in_background() -> AsyncIterator[None]:
    task = asyncio.create_task(run_worker_forever())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
