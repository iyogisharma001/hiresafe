"""Background tasks run by the Procrastinate worker."""

import asyncio
import logging
import uuid
from functools import lru_cache

from procrastinate.exceptions import AlreadyEnqueued
from procrastinate.jobs import Status
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.session import get_engine
from app.jobs.app import app
from app.jobs.maintenance import delete_expired, fail_check, find_orphans
from app.jobs.process import process_check
from app.llm.factory import student_facing_llm
from app.llm.guard import CircuitBreaker, Guard, SpendLedger

logger = logging.getLogger(__name__)

# How often a check is tried when the worker keeps dying on it.
MAX_ATTEMPTS = 3
# A live worker reports every 10 seconds.
WORKER_LOST_AFTER_S = 60


@lru_cache
def get_guard() -> Guard:
    """One guard per worker process: the cap is shared through Postgres, the breaker is local."""
    settings = get_settings()
    return Guard(
        ledger=SpendLedger(get_engine(), settings.llm_daily_cap_usd),
        breaker=CircuitBreaker(settings.llm_breaker_failures, settings.llm_breaker_pause_s),
        call_timeout_s=settings.llm_call_timeout_s,
        total_timeout_s=settings.llm_total_timeout_s,
    )


def _sessions() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


@app.task(name="ping", queue="default")
def ping(message: str) -> str:
    """Smoke-test task used to check that the worker picks up jobs."""
    return f"pong: {message}"


@app.task(name="analyze_check", queue="default")
def analyze_check(check_id: str) -> str:
    return process_check(
        uuid.UUID(check_id), _sessions(), student_facing_llm(get_settings()), guard=get_guard()
    )


# The two tasks below are scheduled by the worker itself, not by the hosting provider, so they run
# wherever the worker runs. Every worker may try; Procrastinate queues each scheduled time once.


@app.periodic(cron="7 * * * *")
@app.task(name="retention", queue="default")
async def retention(timestamp: int) -> None:
    """Hourly: delete expired reports, old hashed IPs and finished job records."""

    def run() -> int:
        with _sessions()() as session:
            return delete_expired(session)

    await app.job_manager.delete_old_jobs(
        nb_hours=24, include_failed=True, include_cancelled=True, include_aborted=True
    )
    logger.info("Retention finished: %d checks deleted", await asyncio.to_thread(run))


@app.periodic(cron="*/5 * * * *")
@app.task(name="recover_stuck_checks", queue="default")
async def recover_stuck_checks(timestamp: int) -> None:
    """Every 5 minutes: finish checks whose worker died or whose job was lost."""

    def fail(check_id: str) -> None:
        with _sessions()() as session:
            fail_check(session, uuid.UUID(check_id))

    def orphans() -> list[uuid.UUID]:
        with _sessions()() as session:
            return find_orphans(session)

    for job in await app.job_manager.get_stalled_jobs(seconds_since_heartbeat=WORKER_LOST_AFTER_S):
        is_check = job.task_name == analyze_check.name
        if is_check and job.attempts + 1 < MAX_ATTEMPTS:
            await app.job_manager.retry_job(job)
            continue
        # Maintenance jobs need no retry: they are scheduled again anyway.
        await app.job_manager.finish_job(job, Status.FAILED, delete_job=False)
        if is_check:
            await asyncio.to_thread(fail, str(job.task_kwargs["check_id"]))
    for check_id in await asyncio.to_thread(orphans):
        # AlreadyEnqueued: the check got a job in the meantime.
        try:
            await analyze_check.configure(queueing_lock=str(check_id)).defer_async(
                check_id=str(check_id)
            )
        except AlreadyEnqueued:
            continue
