"""Test fixtures.

Database tests use a separate database (default "hiresafe_test") on the same
Postgres server as DATABASE_URL. It is created fresh for each test run and
migrated with Alembic, so the migrations are tested too.
"""

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.session import get_session
from app.main import create_app

API_DIR = Path(__file__).resolve().parents[1]
TEST_DB_NAME = "hiresafe_test"


def alembic_config(url: str) -> Config:
    config = Config(str(API_DIR / "alembic.ini"))
    config.attributes["database_url"] = url
    return config


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    base_url = make_url(get_settings().database_url)
    test_url = base_url.set(database=TEST_DB_NAME)
    admin = create_engine(base_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    url = test_url.render_as_string(hide_password=False)
    command.upgrade(alembic_config(url), "heads")
    yield url
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)'))
    admin.dispose()


class RecordingQueue:
    """Stands in for Procrastinate in API tests: records which checks were queued."""

    def __init__(self) -> None:
        self.queued: list[uuid.UUID] = []

    async def enqueue(self, check_id: uuid.UUID) -> None:
        self.queued.append(check_id)


@pytest.fixture
def queue() -> RecordingQueue:
    return RecordingQueue()


@pytest.fixture
def session_factory(database_url: str) -> Iterator[sessionmaker[Session]]:
    engine = create_engine(database_url)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def client(session_factory: sessionmaker[Session], queue: RecordingQueue) -> Iterator[TestClient]:
    def override_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    # Every test starts with unused rate limits.
    with session_factory() as session:
        session.execute(text("DELETE FROM rate_limits"))
        session.commit()
    app = create_app(job_queue=queue)
    app.dependency_overrides[get_session] = override_session
    with TestClient(app) as test_client:
        yield test_client
