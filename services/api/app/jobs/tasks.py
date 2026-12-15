"""Background tasks run by the Procrastinate worker."""

import uuid

from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.session import get_engine
from app.jobs.app import app
from app.jobs.process import process_check
from app.llm.factory import get_llm_client


@app.task(name="ping", queue="default")
def ping(message: str) -> str:
    """Smoke-test task used to check that the worker picks up jobs."""
    return f"pong: {message}"


@app.task(name="analyze_check", queue="default")
def analyze_check(check_id: str) -> str:
    factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return process_check(uuid.UUID(check_id), factory, get_llm_client(get_settings()))
