"""Background tasks run by the Procrastinate worker."""

import uuid
from functools import lru_cache

from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.session import get_engine
from app.jobs.app import app
from app.jobs.process import process_check
from app.llm.factory import student_facing_llm
from app.llm.guard import CircuitBreaker, Guard, SpendLedger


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


@app.task(name="ping", queue="default")
def ping(message: str) -> str:
    """Smoke-test task used to check that the worker picks up jobs."""
    return f"pong: {message}"


@app.task(name="analyze_check", queue="default")
def analyze_check(check_id: str) -> str:
    factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return process_check(
        uuid.UUID(check_id), factory, student_facing_llm(get_settings()), guard=get_guard()
    )
