"""The API puts checks on the job queue through this small interface."""

import uuid
from typing import Protocol

from app.jobs.tasks import analyze_check


class JobQueue(Protocol):
    async def enqueue(self, check_id: uuid.UUID) -> None: ...


class ProcrastinateQueue:
    """Production queue. The Procrastinate app must be open (see app.main lifespan)."""

    async def enqueue(self, check_id: uuid.UUID) -> None:
        # The queueing lock stops a second job for the same check while one is waiting.
        await analyze_check.configure(queueing_lock=str(check_id)).defer_async(
            check_id=str(check_id)
        )
