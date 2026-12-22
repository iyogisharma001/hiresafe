"""Database engine and session factory."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # hide_parameters: errors reach the logs, and values could hold offer text.
    return create_engine(get_settings().database_url, pool_pre_ping=True, hide_parameters=True)


def get_session() -> Iterator[Session]:
    """FastAPI dependency that yields a session and always closes it."""
    factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    with factory() as session:
        yield session
